using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Runtime.Serialization;
using System.Security.Cryptography;
using System.Threading;

namespace Stipple
{
    [DataContract] public sealed class Piece { [DataMember] public string name = "", sha256 = ""; [DataMember] public long size; }

    /// <summary>What disk/publish.sh writes next to the installer: its pieces, with sizes and checksums.</summary>
    [DataContract]
    public sealed class Published { [DataMember] public string image = "", tag = "", sha256 = ""; [DataMember] public long size; [DataMember] public List<Piece> parts = new List<Piece>(); }

    /// <summary>Gets the installer. Goes on where it stopped: after a lost connection, and also after a restart of the PC.</summary>
    public sealed class Download
    {
        readonly string home, folder;
        public Func<bool> Stop = () => false;
        public Action<long, bool> Progress = delegate { };                   // bytes that are there; and whether the connection is gone at the moment
        public int Patience = 12;                                            // how often in a row it may fail, with longer and longer waits in between
        public Func<int, int> Wait = failed => Math.Min(30, 1 << Math.Min(failed, 5)) * 1000;
        public int Silence = 30000;                                          // milliseconds without a single byte: then the connection is dead, even if nobody says so. The speed is looked at just as often
        const int Slowest = 10000;                                           // bytes a second. A connection that only trickles is as good as none: a new one usually has the old speed again
        long best;                                                           // bytes a second

        /// <summary>home: the address of the project's releases, with a slash at the end.</summary>
        public Download(string home, string folder) { this.home = home; this.folder = folder; }

        static HttpWebRequest Ask(string address, long from, int silence = 30000)
        {
#pragma warning disable SYSLIB0014
            var request = (HttpWebRequest)WebRequest.Create(address);
#pragma warning restore SYSLIB0014
            request.UserAgent = "Stipple-Setup"; request.Timeout = request.ReadWriteTimeout = silence; request.AllowAutoRedirect = true;
            if (from > 0) request.AddRange(from);
            return request;
        }

        /// <summary>name: "stipple" or "stipple-gtx".</summary>
        public static Published Look(string home, string name)
        {
            try
            {
                using (var answer = (HttpWebResponse)Ask(home + "latest/download/" + name + ".json", 0).GetResponse()) using (var text = new StreamReader(answer.GetResponseStream()))
                {
                    var found = Facts.Read<Published>(text.ReadToEnd());
                    if (found.parts.Count == 0 || found.parts.Sum(p => p.size) != found.size || found.parts.Any(p => p.name.IndexOfAny(new[] { '/', '\\', ':' }) >= 0 || p.sha256.Length != 64 || p.size <= 0)) throw new Trouble("The list of the installer's files is damaged.");
                    return found;
                }
            }
            catch (WebException e) { var answer = e.Response as HttpWebResponse; throw new Trouble(answer != null && answer.StatusCode == HttpStatusCode.NotFound ? "There is no finished installer on GitHub yet. Look at the “Actions” page of the project." : "GitHub can't be reached. Check the internet connection.", e); }
            catch (SerializationException e) { throw new Trouble("The answer from GitHub makes no sense. Is there a page to sign in for this internet connection?", e); }
        }

        static string Place(string folder, Piece piece) { return Path.Combine(folder, piece.sha256.Substring(0, 16) + ".piece"); }
        /// <summary>How much of it is on the PC already.</summary>
        public static long There(string folder, Published all) { return all.parts.Sum(p => { var file = new FileInfo(Place(folder, p)); return file.Exists ? Math.Min(file.Length, p.size) : 0; }); }

        public List<string> Get(Published all)
        {
            Directory.CreateDirectory(folder); long before = 0; var files = new List<string>();
            foreach (var old in Directory.GetFiles(folder, "*.piece").Where(f => all.parts.All(p => Place(folder, p) != f))) File.Delete(old);          // of an older version
            foreach (var piece in all.parts)
            {
                var file = Place(folder, piece); var good = false;
                for (var round = 0; round < 3 && !good; round++) { Fetch(all, piece, file, before); good = Sum(file) == piece.sha256.ToLowerInvariant(); if (!good) File.Delete(file); }
                if (!good) throw new Trouble("The download arrived damaged three times in a row. Try again later.");
                files.Add(file); before += piece.size;
            }
            return files;
        }

        void Fetch(Published all, Piece piece, string file, long before)
        {
            var address = home + (all.tag == "" ? "latest/download/" : "download/" + all.tag + "/") + piece.name; var buffer = new byte[1 << 18];
            for (var failed = 0; ;)
            {
                var have = File.Exists(file) ? new FileInfo(file).Length : 0; if (have > piece.size) { File.Delete(file); have = 0; }
                Progress(before + have, false); if (have == piece.size) return;
                var request = Ask(address, have, Silence); var clock = new Stopwatch(); long came = 0, look = 0, then = 0;
                try
                {
                    using (var answer = (HttpWebResponse)request.GetResponse())
                    {
                        if (have > 0 && answer.StatusCode != HttpStatusCode.PartialContent) have = 0;                                                 // it starts from the front again
                        using (var from = answer.GetResponseStream()) using (var to = new FileStream(file, have > 0 ? FileMode.Append : FileMode.Create, FileAccess.Write, FileShare.None))
                        {
                            clock.Start();
                            try
                            {
                                for (int got; have <= piece.size && (got = from.Read(buffer, 0, buffer.Length)) > 0;)
                                {
                                    if (Stop()) throw new OperationCanceledException();
                                    to.Write(buffer, 0, got); have += got; came += got; Progress(before + have, false);
                                    var now = clock.ElapsedMilliseconds; if (now - look < Silence) continue;
                                    var speed = (came - then) * 1000 / (now - look); if (speed < Math.Max(Slowest, best / 20) && have < piece.size) { best /= 4; throw new IOException("The connection has become very slow."); }
                                    best = Math.Max(best, speed); look = now; then = came;
                                }
                            }
                            catch { request.Abort(); throw; }                                                                                          // otherwise Windows waits for the rest of it, and allows only two at a time
                        }
                    }
                    if (have == piece.size) return;
                    throw new IOException("The connection was closed.");
                }
                catch (Exception e) when (e is WebException || e is IOException && !Full(e))
                {
                    if (Stop()) throw new OperationCanceledException();
                    failed = came > 0 && came * 1000 >= Slowest * Math.Max(1, clock.ElapsedMilliseconds) ? 1 : failed + 1;
                    if (failed > Patience) throw new Trouble("The internet connection was lost. Try again later: what is here already is kept.", e);
                    Progress(before + (File.Exists(file) ? new FileInfo(file).Length : 0), true);
                    for (var left = Wait(failed); left > 0 && !Stop(); left -= 200) Thread.Sleep(200);
                }
            }
        }

        static bool Full(Exception e) { var code = e.HResult & 0xffff; return code == 112 || code == 39; }

        string Sum(string file)
        {
            using (var sha = SHA256.Create()) using (var from = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20, FileOptions.SequentialScan))
            {
                var buffer = new byte[1 << 20]; int got;
                while ((got = from.Read(buffer, 0, buffer.Length)) > 0) { if (Stop()) throw new OperationCanceledException(); sha.TransformBlock(buffer, 0, got, null, 0); }
                sha.TransformFinalBlock(buffer, 0, 0); return string.Concat(sha.Hash.Select(b => b.ToString("x2")));
            }
        }
    }
}
