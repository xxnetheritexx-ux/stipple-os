using System;
using System.Security.Cryptography;
using System.Text;

namespace Stipple
{
    /// <summary>Scrambles a password the way Linux stores it (SHA-512 crypt, "$6$"). The password itself is never written anywhere.</summary>
    public static class Crypt
    {
        const string Alphabet = "./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
        const int Rounds = 5000;

        public static string Scramble(string password)
        {
            var random = new byte[16];
            using (var source = RandomNumberGenerator.Create()) source.GetBytes(random);
            var salt = new StringBuilder();
            foreach (var b in random) salt.Append(Alphabet[b & 63]);
            return Scramble(password, salt.ToString());
        }

        public static string Scramble(string password, string salt)
        {
            byte[] key = Encoding.UTF8.GetBytes(password), grain = Encoding.ASCII.GetBytes(salt), a, b, p, s;
            using (var sha = SHA512.Create())
            {
                b = Hash(sha, key, grain, key);
                using (var mix = new System.IO.MemoryStream())
                {
                    mix.Write(key, 0, key.Length); mix.Write(grain, 0, grain.Length);
                    Fill(mix, b, key.Length);
                    for (var n = key.Length; n > 0; n >>= 1) if ((n & 1) != 0) mix.Write(b, 0, 64); else mix.Write(key, 0, key.Length);
                    a = sha.ComputeHash(mix.ToArray());
                }
                using (var mix = new System.IO.MemoryStream()) { for (var i = 0; i < key.Length; i++) mix.Write(key, 0, key.Length); p = Stretch(sha.ComputeHash(mix.ToArray()), key.Length); }
                using (var mix = new System.IO.MemoryStream()) { for (var i = 0; i < 16 + a[0]; i++) mix.Write(grain, 0, grain.Length); s = Stretch(sha.ComputeHash(mix.ToArray()), grain.Length); }
                for (var i = 0; i < Rounds; i++)
                    using (var mix = new System.IO.MemoryStream())
                    {
                        Add(mix, i % 2 != 0 ? p : a);
                        if (i % 3 != 0) Add(mix, s);
                        if (i % 7 != 0) Add(mix, p);
                        Add(mix, i % 2 != 0 ? a : p);
                        a = sha.ComputeHash(mix.ToArray());
                    }
            }
            var text = new StringBuilder("$6$" + salt + "$");
            int x = 0, y = 21, z = 42;
            for (var i = 0; i < 21; i++) { Letters(text, a[x] << 16 | a[y] << 8 | a[z], 4); var old = x; x = y + 1; y = z + 1; z = old + 1; }
            Letters(text, a[63], 2);
            Array.Clear(key, 0, key.Length); Array.Clear(p, 0, p.Length);
            return text.ToString();
        }

        static void Add(System.IO.Stream to, byte[] data) { to.Write(data, 0, data.Length); }
        static void Fill(System.IO.Stream to, byte[] block, int count) { for (; count > 64; count -= 64) to.Write(block, 0, 64); to.Write(block, 0, count); }
        static byte[] Stretch(byte[] block, int count) { var all = new byte[count]; for (var i = 0; i < count; i++) all[i] = block[i % 64]; return all; }
        static void Letters(StringBuilder to, int value, int count) { for (; count > 0; count--) { to.Append(Alphabet[value & 63]); value >>= 6; } }

        static byte[] Hash(HashAlgorithm sha, params byte[][] parts)
        {
            using (var mix = new System.IO.MemoryStream()) { foreach (var part in parts) Add(mix, part); return sha.ComputeHash(mix.ToArray()); }
        }
    }
}
