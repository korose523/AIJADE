using System.Collections.Concurrent;

namespace Aijade.E2E;

/// <summary>Out-of-band browser failures can arrive after the last DOM assertion or while navigating.</summary>
internal sealed class BrowserFaultGuard
{
    private readonly ConcurrentQueue<string> failures = new();

    // Only keep the category here. The opt-in diagnostics log already contains the private stack.
    public void PageError() => failures.Enqueue("Uncaught page error");

    public void ConsoleError(string message)
    {
        if (message.Contains("Unhandled exception rendering component", StringComparison.OrdinalIgnoreCase)
            || message.Contains("crit: Microsoft.AspNetCore.Components", StringComparison.OrdinalIgnoreCase)
            || message.StartsWith("Uncaught ", StringComparison.OrdinalIgnoreCase))
            failures.Enqueue("Unhandled application error");
    }

    public void AssertHealthy() => Assert.Empty(failures);
}

public sealed class BrowserFaultGuardTests
{
    [Fact]
    public void Script_failure_fails_the_run_without_leaking_the_stack()
    {
        var guard = new BrowserFaultGuard();
        guard.PageError();
        Assert.ThrowsAny<Xunit.Sdk.XunitException>(guard.AssertHealthy);
    }

    [Theory]
    [InlineData("crit: Microsoft.AspNetCore.Components.WebAssembly.Rendering.WebAssemblyRenderer[100]")]
    [InlineData("  Unhandled exception rendering component: private detail")]
    [InlineData("Uncaught TypeError: private detail")]
    public void Fatal_console_events_are_counted_even_without_diagnostics(string message)
    {
        var guard = new BrowserFaultGuard();
        guard.ConsoleError(message);
        var error = Assert.ThrowsAny<Xunit.Sdk.XunitException>(guard.AssertHealthy);
        Assert.DoesNotContain("private detail", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void Http_errors_alone_do_not_fail_offline_and_rejection_scenarios()
    {
        var guard = new BrowserFaultGuard();
        guard.ConsoleError("Failed to load resource: net::ERR_FAILED");
        guard.ConsoleError("Failed to load resource: the server responded with a status of 503 (Service Unavailable)");
        guard.AssertHealthy();
    }
}
