using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using Stipple;

/// <summary>The download, against a small server that behaves badly.</summary>
static class Loading
{
    public static void All(Action<string, object?, object?> same)
    {
        var data = new byte[3_000_000]; new Random(1).NextBytes(data); string Hash(byte[] d) => Convert.ToHexString(SHA256.HashData(d)).ToLower(); var a = data[..2_000_000]; var b = data[2_000_000..];
        var list = $"{{\"image\":\"x\",\"tag\":\"T1\",\"size\":{data.Length},\"sha256\":\"{Hash(data)}\",\"parts\":[{{\"name\":\"s.iso.00\",\"size\":{a.Length},\"sha256\":\"{Hash(a)}\"}},{{\"name\":\"s.iso.01\",\"size\":{b.Length},\"sha256\":\"{Hash(b)}\"}}]}}";
        var server = new HttpListener(); var port = 20000 + Environment.ProcessId % 20000; server.Prefixes.Add($"http://127.0.0.1:{port}/"); server.Start(); var mood = ""; var asked = 0; var sent = 0L; var bad = 0; var held = new System.Collections.Generic.List<HttpListenerContext>();
        new Thread(() =>
        {
            while (server.IsListening) try
            {
                var c = server.GetContext(); var path = c.Request.Url!.AbsolutePath; asked++;
                if (mood == "page") { c.Response.OutputStream.Write(Encoding.ASCII.GetBytes("<html>Please sign in")); c.Response.Close(); continue; }
                if (path.EndsWith(".json")) { if (path.Contains("latest/download/stipple.json")) c.Response.OutputStream.Write(Encoding.ASCII.GetBytes(list)); else c.Response.StatusCode = 404; c.Response.Close(); continue; }
                if (path.StartsWith("/away/")) { c.Response.StatusCode = 503; c.Response.Close(); continue; }
                if (!path.StartsWith("/x/")) { if (mood == "gone") { c.Response.Abort(); continue; } c.Response.Redirect("/x" + path); c.Response.Close(); continue; }                 // GitHub sends people on to another address, too
                var d = path.EndsWith("T1/s.iso.00") ? a : path.EndsWith("T1/s.iso.01") ? b : null; if (d == null) { c.Response.StatusCode = 404; c.Response.Close(); continue; }
                var from = 0; var range = c.Request.Headers["Range"]; if (range != null && mood != "whole") { from = int.Parse(range.Split('=')[1].TrimEnd('-')); c.Response.StatusCode = 206; }
                var part = d[from..]; if (mood == "damaged") { part = (byte[])part.Clone(); part[5] ^= 1; mood = ""; }
                c.Response.ContentLength64 = part.Length;
                if (mood is "silent" or "trickles" or "tired" or "always slow")                                       // these connections stay, but nothing sensible comes any more
                {
                    var how = mood; if (mood != "always slow" && ++bad == 3) mood = ""; held.Add(c);
                    new Thread(() =>
                    {
                        void Give(int at, int many) { c.Response.OutputStream.Write(part, at, many); c.Response.OutputStream.Flush(); }
                        try
                        {
                            var at = 0; if (how == "silent") { Give(0, 200_000); return; }
                            if (how == "tired") for (; at < 600_000; at += 50_000) { Give(at, 50_000); Thread.Sleep(50); }
                            for (var step = how == "tired" ? 400 : 5; at + step < part.Length; at += step) { Give(at, step); Thread.Sleep(20); }
                        }
                        catch (Exception e) when (e is HttpListenerException or IOException or ObjectDisposedException) { }
                    }) { IsBackground = true }.Start(); continue;
                }
                var n = mood is "drops" or "whole" ? Math.Min(part.Length, 700_000) : part.Length;
                sent += n; c.Response.OutputStream.Write(part, 0, n); if (n < part.Length) c.Response.Abort(); else c.Response.Close(); if (mood == "whole") mood = "";
            }
            catch (Exception e) when (e is HttpListenerException or IOException or ObjectDisposedException) { }
        }) { IsBackground = true }.Start();
        var home = $"http://127.0.0.1:{port}/"; var folder = Directory.CreateTempSubdirectory("load").FullName; byte[] All(System.Collections.Generic.List<string> f) => f.SelectMany(File.ReadAllBytes).ToArray();
        Download New(string where = "") => new(home + where, folder) { Wait = n => 1, Patience = 5 }; void Empty() { foreach (var f in Directory.GetFiles(folder)) File.Delete(f); sent = 0; asked = 0; } string Said(Action act) { try { act(); return ""; } catch (Trouble t) { return t.Message; } catch (OperationCanceledException) { return "stopped"; } }
        void True(string what, bool ok) => same(what, ok, true);

        var all = Download.Look(home, "stipple"); same("list", $"{all.tag}|{all.size}|{all.parts.Count}", "T1|3000000|2"); True("no installer yet", Said(() => Download.Look(home, "stipple-gtx")).Contains("no finished installer")); mood = "page"; True("a page to sign in", Said(() => Download.Look(home, "stipple")).Contains("sign in")); mood = ""; True("no internet", Said(() => Download.Look("http://127.0.0.1:1/", "stipple")).Contains("can't be reached"));
        long last = 0; var load = New(); load.Progress = (n, gone) => { if (n < last) last = -1000000000; else last = n; }; var files = load.Get(all); True("complete", All(files).SequenceEqual(data) && last == data.Length); sent = 0; New().Get(all); same("nothing twice", sent, 0L);
        Empty(); mood = "drops"; var breaks = 0; load = New(); load.Progress = (n, gone) => { if (gone) breaks++; }; True("connection breaks all the time", All(load.Get(all)).SequenceEqual(data) && breaks >= 3); True("goes on where it was", sent == data.Length); mood = "";
        Empty(); File.WriteAllBytes(files[0], a[..500_000]); mood = "whole"; True("a server that can't go on", All(New().Get(all)).SequenceEqual(data)); Empty(); File.WriteAllBytes(files[0], a[..500_000]); same("counts what is there", Download.There(folder, all), 500000L); New().Get(all); same("only the rest", sent, 2500000L);
        Empty(); mood = "damaged"; True("damaged once", All(New().Get(all)).SequenceEqual(data)); File.WriteAllBytes(files[1], new byte[b.Length]); True("damaged on the disk", All(New().Get(all)).SequenceEqual(data));
        File.WriteAllText(Path.Combine(folder, "0123456789abcdef.piece"), "old"); File.WriteAllText(Path.Combine(folder, "mine.txt"), "mine"); New().Get(all); True("old pieces go, other files stay", Directory.GetFiles(folder).Length == 3 && File.Exists(Path.Combine(folder, "mine.txt")));
        foreach (var how in new[] { "silent", "trickles", "tired" })
        {
            Empty(); bad = 0; mood = how; var again = 0; load = New(); load.Silence = 500; load.Progress = (n, gone) => { if (gone) again++; }; var clock = System.Diagnostics.Stopwatch.StartNew();
            True($"a connection that is {how}, three times", All(load.Get(all)).SequenceEqual(data)); same($"{how}: a new one each time", again, 3); True($"{how}: soon, {clock.ElapsedMilliseconds} ms", clock.ElapsedMilliseconds < 8000);
        }
        Empty(); mood = "always slow"; load = New(); load.Silence = 200; True("always slow", Said(() => load.Get(all)).Contains("connection was lost")); mood = "";
        Empty(); mood = "gone"; True("gone for good", Said(() => New().Get(all)).Contains("connection was lost")); mood = ""; True("not there", Said(() => New("away/").Get(all)).Contains("connection was lost")); load = New(); var count = 0; load.Stop = () => ++count > 3; same("stopped", Said(() => load.Get(all)), "stopped"); True("and goes on", All(New().Get(all)).SequenceEqual(data));
        server.Stop();
    }
}
