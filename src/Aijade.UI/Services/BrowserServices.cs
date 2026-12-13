using System.Text.Json.Nodes;

using Aijade.Client.Api;
using Aijade.Client.Chat;
using Aijade.Client.Settings;

using Microsoft.JSInterop;

namespace Aijade.UI.Services;

// Platform services backed by the browser (also used inside the MAUI web view): localStorage, the session token, the
// microphone with voice-activity detection and speech recognition, audio playback with a lip-sync level, and the stage.

public sealed class BrowserKeyValueStore(IJSRuntime js) : IKeyValueStore
{
    public ValueTask<string?> GetAsync(string key) => js.InvokeAsync<string?>("localStorage.getItem", key);

    public ValueTask SetAsync(string key, string value) => js.InvokeVoidAsync("localStorage.setItem", key, value);

    public ValueTask RemoveAsync(string key) => js.InvokeVoidAsync("localStorage.removeItem", key);
}

public sealed class BrowserTokenStore(IKeyValueStore store) : ITokenStore
{
    public const string Key = "aijade.session";

    public ValueTask<string?> GetAsync() => store.GetAsync(Key);

    public ValueTask SetAsync(string? token) => token is null ? store.RemoveAsync(Key) : store.SetAsync(Key, token);
}

/// <summary>Microphone input: device list, VAD or push-to-talk capture, recognition through the Web Speech API.</summary>
public sealed class VoiceInput(IJSRuntime js, AijadeApi api) : IAsyncDisposable
{
    private IJSObjectReference? module;
    private DotNetObjectReference<VoiceInput>? self;

    public event Action<string, bool>? Transcript;

    public event Action<double>? Level;

    public event Action<string>? Failed;

    public event Action<bool>? SpeakingChanged;

    private async ValueTask<IJSObjectReference> ModuleAsync() => module ??= await js.InvokeAsync<IJSObjectReference>("import", "./_content/Aijade.UI/voice.js");

    public async Task<IReadOnlyList<(string Id, string Label)>> DevicesAsync()
    {
        var list = await (await ModuleAsync()).InvokeAsync<JsonArray>("devices");
        return list.Select(d => (d!["id"]!.GetValue<string>(), d["label"]!.GetValue<string>())).ToList();
    }

    /// <summary>Start listening; a failure (no permission, no device, no recognition support) is reported, never thrown away.</summary>
    public async Task StartAsync(VoiceSettings settings, string locale)
    {
        self ??= DotNetObjectReference.Create(this);
        language = locale.Split('-')[0];
        await (await ModuleAsync()).InvokeVoidAsync("start", self, new
        {
            deviceId = settings.InputDeviceId, vad = settings.VadEnabled, threshold = settings.VadThreshold, pushToTalkKey = settings.PushToTalkKey, lang = locale,
            recognition = settings.Recognition,
        });
    }

    public async Task StopAsync()
    {
        if (module is not null)
            await module.InvokeVoidAsync("stop");
    }

    [JSInvokable] public void OnTranscript(string text, bool final) => Transcript?.Invoke(text, final);

    [JSInvokable] public void OnLevel(double level) => Level?.Invoke(level);

    [JSInvokable] public void OnError(string message) => Failed?.Invoke(message);

    private string? language;

    /// <summary>A recorded utterance (server recognition): transcribed by the server and reported as a final transcript.</summary>
    [JSInvokable]
    public async Task OnUtterance(byte[] audio, string mime, double seconds)
    {
        try
        {
            var text = await api.TranscribeAsync(audio, mime, language, seconds);
            if (text.Trim().Length > 0)
                Transcript?.Invoke(text.Trim(), true);
        }
        catch (AijadeApiException e)
        {
            Failed?.Invoke($"server recognition: {e.Message}");
        }
        catch (HttpRequestException e)
        {
            Failed?.Invoke($"server recognition: {e.Message}");
        }
    }

    [JSInvokable] public void OnSpeaking(bool speaking) => SpeakingChanged?.Invoke(speaking);

    public async ValueTask DisposeAsync()
    {
        if (module is not null)
        {
            try
            {
                await module.InvokeVoidAsync("stop");
                await module.DisposeAsync();
            }
            catch (JSDisconnectedException)
            {
            }
        }
        self?.Dispose();
    }
}

/// <summary>The stage selects an installed Live2D skin, a configured MMD model, or the built-in avatar.</summary>
public sealed class StageHost(IJSRuntime js, IClientHost host) : IAsyncDisposable
{
    private Task<IJSObjectReference>? module;
    private string? canvasOwner;
    private bool disposed;

    private Task<IJSObjectReference> ModuleAsync()
    {
        ObjectDisposedException.ThrowIf(disposed, this);
        if (module is { IsCanceled: true } or { IsFaulted: true })
            module = null;
        return module ??= js.InvokeAsync<IJSObjectReference>("import", "./_content/Aijade.UI/stage.js").AsTask();
    }

    /// <returns>The renderer actually used ("live2d", "mmd", or "avatar") and its asset version hash, if any.</returns>
    public async Task<JsonObject> MountAsync(string canvasId, StageSettings settings)
    {
        var browser = await ModuleAsync();
        if (disposed)
            return new JsonObject { ["renderer"] = "unmounted" };
        canvasOwner = canvasId;
        return await browser.InvokeAsync<JsonObject>("mount", canvasId, new { modelUrl = host.Resolve(settings.ModelUrl), motionUrl = host.Resolve(settings.IdleMotionUrl), background = settings.Background, transparent = settings.BackgroundImage is { Length: > 0 }, scale = settings.Scale, beatSync = settings.BeatSync, physics = settings.Physics, cameraFollow = settings.CameraFollow });
    }

    /// <summary>The stage container's CSS: the background colour, and the picture (if any) behind the transparent canvas.</summary>
    public string BackgroundStyle(StageSettings settings)
    {
        var style = $"background-color:{CssColor(settings.Background)};";
        if (settings.BackgroundImage is { Length: > 0 } image)
        {
            var url = image.StartsWith("data:", StringComparison.Ordinal) ? image : host.Resolve(image) ?? image;
            var fit = settings.BackgroundFit == "contain" ? "contain" : "cover";
            style += $"background-image:url(\"{url.Replace("\\", "%5C", StringComparison.Ordinal).Replace("\"", "%22", StringComparison.Ordinal)}\");background-size:{fit};background-position:center;background-repeat:no-repeat;";
        }
        return style;
    }

    private static string CssColor(string color) =>
        System.Text.RegularExpressions.Regex.IsMatch(color, "^#[0-9a-fA-F]{3,8}$") ? color : "#1e2230";

    /// <summary>Shrink an uploaded picture to fit maxSide and return a JPEG data: URL.</summary>
    public async Task<string> FitImageAsync(byte[] bytes, string mime, int maxSide = 1600) =>
        await (await ModuleAsync()).InvokeAsync<string>("fitImage", bytes, mime, maxSide);

    // An import for image settings does not own a canvas. Ignore callbacks after panel disposal.
    private async ValueTask<IJSObjectReference?> ActiveCanvasAsync()
    {
        if (disposed || canvasOwner is null || module is null)
            return null;
        var browser = await module;
        return disposed ? null : browser;
    }

    /// <summary>Apply an expression vector; returns the parameter map the renderer actually applied (the receipt's content).</summary>
    public async Task<JsonObject> ApplyAsync(Aijade.Memory.Contracts.PerformanceIntent intent) =>
        await ActiveCanvasAsync() is { } browser ? await browser.InvokeAsync<JsonObject>("apply", new
        {
            expression = intent.Expression, face = intent.Face, gaze = intent.Gaze, gesture = intent.Gesture, posture = intent.Posture, duration = intent.Duration,
        }, canvasOwner) : new JsonObject();

    /// <summary>The speech level, with the vowel shape (a, i, u, e, o) and lip closure of the aligned text when there is one.</summary>
    public async Task MouthAsync(double open, double[]? vowels = null, double lips = 0)
    {
        if (await ActiveCanvasAsync() is { } browser)
            await browser.InvokeVoidAsync("mouth", open, vowels, lips, canvasOwner);
    }

    /// <summary>A selfie from the stage (ADR-003): the JPEG and the renderer that took it, or null when it cannot take one.</summary>
    public async Task<(byte[] Picture, string Renderer)?> SelfieAsync()
    {
        if (await ActiveCanvasAsync() is not { } browser)
            return null;
        var shot = await browser.InvokeAsync<JsonObject?>("selfie", canvasOwner);
        if (disposed || shot?["dataUrl"]?.GetValue<string>() is not { } url || url.IndexOf(',', StringComparison.Ordinal) is var comma && comma < 0)
            return null;
        return (Convert.FromBase64String(url[(comma + 1)..]), shot["renderer"]?.GetValue<string>() ?? "avatar");
    }

    /// <summary>A beat from the music (strength 0–1): the stage nods with it.</summary>
    public async Task BeatAsync(double strength)
    {
        if (await ActiveCanvasAsync() is { } browser)
            await browser.InvokeVoidAsync("beat", strength, canvasOwner);
    }

    public async ValueTask DisposeAsync()
    {
        if (disposed)
            return;
        disposed = true;
        if (module is null)
            return;
        IJSObjectReference browser;
        try { browser = await module; }
        catch (Exception error) when (error is JSDisconnectedException or JSException or OperationCanceledException) { return; }
        try
        {
            try
            {
                if (canvasOwner is not null)
                    await browser.InvokeVoidAsync("unmount", canvasOwner);
            }
            finally
            {
                await browser.DisposeAsync();
            }
        }
        catch (JSDisconnectedException)
        {
        }
    }
}

/// <summary>
/// Plays synthesized speech and reports the output level for lip sync; with a plan from the aligned text (ADR-003) also the
/// vowel shape and lip closure at each moment of the audio.
/// </summary>
public sealed class AudioOutput(IJSRuntime js)
{
    private IJSObjectReference? module;

    public async Task PlayAsync(byte[] audio, DotNetObjectReference<LipSyncSink>? sink, Aijade.Client.Companion.LipSyncPlan? plan = null)
    {
        module ??= await js.InvokeAsync<IJSObjectReference>("import", "./_content/Aijade.UI/audio.js");
        await module.InvokeVoidAsync("play", audio, sink, plan);
    }
}

public sealed class LipSyncSink(Func<double, double[]?, double, Task> onMouth)
{
    [JSInvokable] public Task OnMouth(double level, double[]? vowels, double lips) => onMouth(level, vowels, lips);
}

/// <summary>Screen / camera frames and attached images for the vision module (see vision.js).</summary>
public sealed class VisionCapture(IJSRuntime js) : IAsyncDisposable
{
    private IJSObjectReference? module;
    private DotNetObjectReference<VisionCapture>? self;

    /// <summary>The user stopped sharing from the browser's own controls.</summary>
    public event Action? Ended;

    private async ValueTask<IJSObjectReference> ModuleAsync() => module ??= await js.InvokeAsync<IJSObjectReference>("import", "./_content/Aijade.UI/vision.js");

    /// <summary>Start sharing; null on success, otherwise why it could not start.</summary>
    public async Task<string?> StartAsync(VisionSource source)
    {
        self ??= DotNetObjectReference.Create(this);
        return await (await ModuleAsync()).InvokeAsync<string?>("start", self, source == VisionSource.Camera ? "camera" : "screen");
    }

    public async Task<string?> GrabAsync(int maxWidth) => module is null ? null : await module.InvokeAsync<string?>("grab", maxWidth);

    public async Task<string?> DownscaleAsync(byte[] bytes, string mime, int maxWidth) => await (await ModuleAsync()).InvokeAsync<string?>("downscale", bytes, mime, maxWidth);

    public async Task StopAsync()
    {
        if (module is not null)
            await module.InvokeVoidAsync("stop");
    }

    [JSInvokable] public void OnEnded() => Ended?.Invoke();

    public async ValueTask DisposeAsync()
    {
        if (module is not null)
        {
            try
            {
                await module.InvokeVoidAsync("stop");
                await module.DisposeAsync();
            }
            catch (JSDisconnectedException)
            {
            }
        }
        self?.Dispose();
    }
}
