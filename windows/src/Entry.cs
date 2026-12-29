using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;

namespace Stipple
{
    /// <summary>One line in the computer's own list of systems ("Boot0001"), as the firmware stores it.</summary>
    public sealed class Entry
    {
        public string Name = "", File = "";
        public int Partition;
        public ulong Start, Size;                                            // in sectors of the disk
        public Guid Id;                                                      // of the partition
        public bool Active = true;

        /// <summary>Attributes, length of the path, name, then the path: which partition, which file, end.</summary>
        public byte[] ToBytes()
        {
            var file = Encoding.Unicode.GetBytes(File + "\0");
            using (var path = new MemoryStream()) using (var p = new BinaryWriter(path))
            {
                p.Write((byte)4); p.Write((byte)1); p.Write((ushort)42); p.Write((uint)Partition); p.Write(Start); p.Write(Size); p.Write(Id.ToByteArray()); p.Write((byte)2); p.Write((byte)2);      // a partition, GPT, known by its GUID
                p.Write((byte)4); p.Write((byte)4); p.Write((ushort)(4 + file.Length)); p.Write(file);
                p.Write((byte)0x7f); p.Write((byte)0xff); p.Write((ushort)4);
                p.Flush();
                using (var all = new MemoryStream()) using (var w = new BinaryWriter(all))
                {
                    w.Write(Active ? 1u : 0u); w.Write((ushort)path.Length); w.Write(Encoding.Unicode.GetBytes(Name + "\0")); w.Write(path.ToArray()); w.Flush();
                    return all.ToArray();
                }
            }
        }

        /// <summary>Null for entries that don't start a file from a partition (network, a whole disk).</summary>
        public static Entry Parse(byte[] d)
        {
            try
            {
                var entry = new Entry { Active = (BitConverter.ToUInt32(d, 0) & 1) != 0 };
                int length = BitConverter.ToUInt16(d, 4), at = 6;
                while (BitConverter.ToUInt16(d, at) != 0) { entry.Name += (char)BitConverter.ToUInt16(d, at); at += 2; }
                at += 2;
                for (var end = Math.Min(d.Length, at + length); at + 4 <= end;)
                {
                    int type = d[at], kind = d[at + 1], size = BitConverter.ToUInt16(d, at + 2);
                    if (size < 4 || type == 0x7f) break;
                    if (type == 4 && kind == 1 && size >= 42 && d[at + 41] == 2)
                    {
                        entry.Partition = (int)BitConverter.ToUInt32(d, at + 4); entry.Start = BitConverter.ToUInt64(d, at + 8); entry.Size = BitConverter.ToUInt64(d, at + 16);
                        entry.Id = new Guid(d.Skip(at + 24).Take(16).ToArray());
                    }
                    if (type == 4 && kind == 4) entry.File += Encoding.Unicode.GetString(d, at + 4, size - 4).Split('\0')[0];
                    at += size;
                }
                return entry.Id != Guid.Empty && entry.File.Length > 0 ? entry : null;
            }
            catch (ArgumentException) { return null; }
            catch (IndexOutOfRangeException) { return null; }
        }

        public static List<ushort> Order(byte[] d) { var all = new List<ushort>(); for (var i = 0; d != null && i + 1 < d.Length; i += 2) all.Add(BitConverter.ToUInt16(d, i)); return all; }
        public static byte[] Order(IEnumerable<ushort> all) { return all.SelectMany(BitConverter.GetBytes).ToArray(); }
    }
}
