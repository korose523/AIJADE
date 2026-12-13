using System.Net;

using Aijade.Server.Product;

using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Http.HttpResults;

namespace Aijade.Tests;

public sealed class Live2DPackageTests
{
    private static DefaultHttpContext Local()
    {
        var context = new DefaultHttpContext();
        context.Connection.RemoteIpAddress = IPAddress.Loopback;
        context.Request.Host = new HostString("localhost", 5124);
        context.Request.Headers["Sec-Fetch-Site"] = "same-origin";
        return context;
    }

    [Fact]
    public void Absent_local_configuration_is_a_non_cacheable_empty_response_only_for_the_manifest()
    {
        var context = Local();
        Assert.IsType<NoContent>(LocalLive2D.Read(context, null, "active.json"));
        Assert.Equal("no-store", context.Response.Headers.CacheControl.ToString());
        Assert.Equal("same-origin", context.Response.Headers["Cross-Origin-Resource-Policy"].ToString());
        Assert.IsType<NotFound>(LocalLive2D.Read(Local(), null, "model/missing.png"));
    }

    [Fact]
    public void Unconfigured_probe_respects_the_same_loopback_and_request_checks()
    {
        var context = Local();
        context.Connection.RemoteIpAddress = null;
        Assert.IsType<NotFound>(LocalLive2D.Read(context, null, "active.json"));
        context = Local();
        context.Request.Headers["Sec-Fetch-Site"] = "cross-site";
        Assert.IsType<NotFound>(LocalLive2D.Read(context, null, "active.json"));
        context = Local();
        context.Request.Headers["Forwarded"] = "for=unknown";
        Assert.IsType<NotFound>(LocalLive2D.Read(context, null, "active.json"));
    }

    [Fact]
    public void Configured_root_keeps_missing_and_present_files_distinct()
    {
        var root = Directory.CreateTempSubdirectory("aijade-package-");
        try
        {
            Assert.IsType<NotFound>(LocalLive2D.Read(Local(), root.FullName, "active.json"));
            var path = Path.Combine(root.FullName, "active.json");
            File.WriteAllText(path, """{"modelUrl":"model/sample.model3.json"}""");
            var result = Assert.IsType<PhysicalFileHttpResult>(LocalLive2D.Read(Local(), root.FullName, "active.json"));
            Assert.Equal(path, result.FileName);
            Assert.Equal("application/json", result.ContentType);
        }
        finally
        {
            root.Delete(true);
        }
    }
}
