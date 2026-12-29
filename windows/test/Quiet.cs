using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Threading;

namespace Stipple
{
    /// <summary>The download on a real Windows, from a server whose connections stay, but go quiet or only trickle.
    /// Five of them, one after the other: Windows allows only two at a time to one address, so none may be left behind.</summary>
    static class Quiet
    {
        public static bool Survived(out string said)
        {
            var data = new byte[3000000]; new Random(1).NextBytes(data); string sum; using (var sha = SHA256.Create()) sum = string.Concat(sha.ComputeHash(data).Select(b => b.ToString("x2")));
            var door = new TcpListener(IPAddress.Loopback, 0); door.Start(); var asked = 0; var held = new List<TcpClient>();
            Action<TcpClient> serve = c =>
            {
                try
                {
                    var to = c.GetStream(); var read = new StreamReader(to, Encoding.ASCII);
                    while (read.ReadLine() != null)
                    {
                        var from = 0; for (string line; !string.IsNullOrEmpty(line = read.ReadLine());) if (line.StartsWith("Range: bytes=", StringComparison.OrdinalIgnoreCase)) from = int.Parse(line.Substring(13).TrimEnd('-'));
                        var head = Encoding.ASCII.GetBytes("HTTP/1.1 " + (from > 0 ? "206 Partial Content\r\nContent-Range: bytes " + from + "-" + (data.Length - 1) + "/" + data.Length : "200 OK") + "\r\nContent-Length: " + (data.Length - from) + "\r\n\r\n");
                        to.Write(head, 0, head.Length); var number = Interlocked.Increment(ref asked);
                        if (number > 5) { to.Write(data, from, data.Length - from); continue; }
                        to.Write(data, from, 200000); if (number % 2 == 1) return;                               // quiet, but not closed
                        for (var at = from + 200000; at < data.Length; at++) { to.Write(data, at, 1); Thread.Sleep(20); }
                    }
                }
                catch (IOException) { } catch (ObjectDisposedException) { }
            };
            new Thread(() =>
            {
                try { while (true) { var c = door.AcceptTcpClient(); held.Add(c); new Thread(() => serve(c)) { IsBackground = true }.Start(); } }
                catch (SocketException) { } catch (ObjectDisposedException) { } catch (InvalidOperationException) { }
            }) { IsBackground = true }.Start();

            var folder = Path.Combine(Path.GetTempPath(), "stipple-quiet-" + Guid.NewGuid().ToString("N")); var clock = Stopwatch.StartNew(); var breaks = 0;
            var load = new Download("http://127.0.0.1:" + ((IPEndPoint)door.LocalEndpoint).Port + "/", folder) { Wait = n => 100, Silence = 2000 }; load.Progress = (n, gone) => { if (gone) breaks++; };
            var all = new Published { tag = "T", size = data.Length, sha256 = sum }; all.parts.Add(new Piece { name = "s", size = data.Length, sha256 = sum });
            var whole = File.ReadAllBytes(load.Get(all).Single()).SequenceEqual(data); door.Stop(); Directory.Delete(folder, true);
            said = breaks + " new connections, " + clock.ElapsedMilliseconds + " ms"; return whole && breaks == 5 && clock.ElapsedMilliseconds < 60000;
        }
    }
}
