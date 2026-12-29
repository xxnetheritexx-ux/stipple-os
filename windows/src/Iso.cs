using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;

namespace Stipple
{
    /// <summary>Several files read as if they were one: the installer comes in pieces.</summary>
    public sealed class Pieces : Stream
    {
        readonly List<FileStream> files = new List<FileStream>();
        readonly List<long> starts = new List<long>();
        readonly long length;
        long at;

        public Pieces(IEnumerable<string> paths)
        {
            foreach (var path in paths)
            {
                var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20, FileOptions.SequentialScan);
                starts.Add(length); files.Add(file); length += file.Length;
            }
        }

        public override int Read(byte[] buffer, int offset, int count)
        {
            if (at >= length || count == 0) return 0;
            var i = starts.Count - 1;
            while (starts[i] > at) i--;
            var inside = at - starts[i];
            if (files[i].Position != inside) files[i].Position = inside;
            var got = files[i].Read(buffer, offset, (int)Math.Min(count, files[i].Length - inside));
            at += got;
            return got;
        }

        public override long Position { get { return at; } set { at = value; } }
        public override long Seek(long offset, SeekOrigin origin) { return at = origin == SeekOrigin.Begin ? offset : origin == SeekOrigin.Current ? at + offset : length + offset; }
        public override long Length { get { return length; } }
        public override bool CanRead { get { return true; } }
        public override bool CanSeek { get { return true; } }
        public override bool CanWrite { get { return false; } }
        public override void Flush() { }
        public override void SetLength(long value) { throw new NotSupportedException(); }
        public override void Write(byte[] buffer, int offset, int count) { throw new NotSupportedException(); }
        protected override void Dispose(bool disposing) { if (disposing) foreach (var f in files) f.Dispose(); base.Dispose(disposing); }
    }

    public sealed class IsoFile
    {
        public string Path;                                                  // with forward slashes, without one at the start
        public long Size;
        public readonly List<KeyValuePair<long, long>> Extents = new List<KeyValuePair<long, long>>();       // where in the image, and how long
    }

    /// <summary>
    /// Reads the installer's disc image. Windows can open such images too, but it cuts long names (it doesn't know "Rock Ridge"), and the installer has many.
    /// </summary>
    public sealed class Iso
    {
        const int Sector = 2048;
        readonly Stream stream;
        int skip;
        public readonly string Label;
        public readonly List<IsoFile> Files = new List<IsoFile>();
        public readonly List<string> Folders = new List<string>();

        public Iso(Stream stream)
        {
            this.stream = stream;
            var head = Bytes(16L * Sector, Sector);
            if (head[0] != 1 || Encoding.ASCII.GetString(head, 1, 5) != "CD001") throw new InvalidDataException("This is not a disc image.");
            Label = Encoding.ASCII.GetString(head, 40, 32).Trim();
            var root = Entry(head, 156);
            // the first entry of the main folder says whether long names are there, and how many bytes to skip in front of them
            var first = Bytes(root.Start, Sector);
            var area = 33 + first[32] + (first[32] % 2 == 0 ? 1 : 0);
            var tags = Tags(first, area, first[0]);
            byte[] sp;
            if (!tags.TryGetValue("SP", out sp) || sp[0] != 0xBE || sp[1] != 0xEF) throw new InvalidDataException("This disc image has no long file names.");
            skip = sp[2];
            Walk(root, "", 0);
        }

        public long Total { get { return Files.Sum(f => f.Size); } }

        sealed class Item { public long Start, Size; public byte Flags; public string Name = ""; public bool Link; }

        byte[] Bytes(long from, long count)
        {
            if (from < 0 || count < 0 || count > 64 << 20 || from + count > stream.Length) throw new InvalidDataException("The disc image is damaged.");
            var data = new byte[count]; stream.Position = from;
            for (var done = 0; done < count;) { var got = stream.Read(data, done, (int)count - done); if (got <= 0) throw new EndOfStreamException(); done += got; }
            return data;
        }

        static long U32(byte[] d, int at) { return BitConverter.ToUInt32(d, at); }

        static Item Entry(byte[] d, int at)
        {
            return new Item { Start = (U32(d, at + 2) + d[at + 1]) * Sector, Size = U32(d, at + 10), Flags = d[at + 25] };
        }

        /// <summary>The extra fields behind an entry. They may go on somewhere else in the image ("CE").</summary>
        Dictionary<string, byte[]> Tags(byte[] d, int at, int end)
        {
            var found = new Dictionary<string, byte[]>();
            for (var hops = 0; hops < 32; hops++)
            {
                byte[] more = null;
                while (at + 4 <= end)
                {
                    int size = d[at + 2];
                    if (size < 4 || at + size > end) break;
                    var name = Encoding.ASCII.GetString(d, at, 2);
                    var body = new byte[size - 4]; Array.Copy(d, at + 4, body, 0, body.Length);
                    if (name == "ST") break;
                    if (name == "CE") more = body;
                    else if (name == "NM" && found.ContainsKey("NM")) found["NM"] = found["NM"].Concat(body.Skip(1)).ToArray();          // a name in several parts
                    else if (!found.ContainsKey(name)) found[name] = body;
                    at += size;
                }
                if (more == null) return found;
                d = Bytes(U32(more, 0) * Sector + U32(more, 8), U32(more, 16)); at = 0; end = d.Length;
            }
            throw new InvalidDataException("The disc image is damaged.");
        }

        void Walk(Item folder, string path, int depth)
        {
            if (depth > 32) throw new InvalidDataException("The disc image is damaged.");
            var d = Bytes(folder.Start, folder.Size);
            IsoFile open = null;                                             // a file of 4 GB and more has several entries behind each other
            for (var at = 0; at < d.Length;)
            {
                int size = d[at];
                if (size == 0) { at = (at / Sector + 1) * Sector; continue; }
                if (size < 34 || at + size > d.Length) throw new InvalidDataException("The disc image is damaged.");
                int nameSize = d[at + 32];
                var item = Entry(d, at);
                var itself = nameSize == 1 && d[at + 33] <= 1;               // "." and ".."
                if (!itself)
                {
                    var tags = Tags(d, at + 33 + nameSize + (nameSize % 2 == 0 ? 1 : 0) + skip, at + size);
                    byte[] name;
                    item.Name = tags.TryGetValue("NM", out name) ? Encoding.UTF8.GetString(name, 1, name.Length - 1) : Encoding.ASCII.GetString(d, at + 33, nameSize).Split(';')[0].TrimEnd('.');
                    item.Link = tags.ContainsKey("SL");
                    // nothing may lead out of the folder that we write to
                    if (item.Name.Length == 0 || item.Name == "." || item.Name == ".." || item.Name.IndexOfAny(new[] { '/', '\\', ':', '*', '?', '"', '<', '>', '|' }) >= 0 || item.Name.Any(c => c < ' ')) throw new InvalidDataException("A strange file name in the disc image: " + item.Name);
                    var full = path.Length == 0 ? item.Name : path + "/" + item.Name;
                    if ((item.Flags & 2) != 0) { Folders.Add(full); Walk(item, full, depth + 1); }
                    else if (!item.Link)
                    {
                        if (open == null) { open = new IsoFile { Path = full }; Files.Add(open); }
                        open.Extents.Add(new KeyValuePair<long, long>(item.Start, item.Size)); open.Size += item.Size;
                        if ((item.Flags & 0x80) == 0) open = null;
                    }
                }
                at += size;
            }
        }

        public void Copy(IsoFile file, Stream to, byte[] buffer, Action<int> progress)
        {
            foreach (var extent in file.Extents)
            {
                stream.Position = extent.Key;
                for (var left = extent.Value; left > 0;)
                {
                    var got = stream.Read(buffer, 0, (int)Math.Min(left, buffer.Length));
                    if (got <= 0) throw new EndOfStreamException("The disc image is not complete.");
                    to.Write(buffer, 0, got); left -= got;
                    if (progress != null) progress(got);
                }
            }
        }

        public string Text(string path)
        {
            var file = Files.FirstOrDefault(f => f.Path.Equals(path, StringComparison.OrdinalIgnoreCase));
            if (file == null) return null;
            using (var memory = new MemoryStream()) { Copy(file, memory, new byte[65536], null); return Encoding.UTF8.GetString(memory.ToArray()); }
        }
    }
}
