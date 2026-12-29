using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;

namespace Stipple
{
    /// <summary>Windows' names for language, keyboard and time zone, and what Linux calls them. The lists come from tools/places.py.</summary>
    public sealed class Places
    {
        readonly HashSet<string> languages = new HashSet<string>(), taken = new HashSet<string>();
        readonly Dictionary<string, string> keyboards = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase), zones = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        // the country to assume when Windows names none that Linux knows
        static readonly Dictionary<string, string> usual = "en US,pt BR,zh CN,es ES,sv SE,da DK,cs CZ,el GR,et EE,ja JP,ko KR,uk UA,vi VN,he IL,ar EG,fa IR,hi IN,nb NO,nn NO,sl SI,sq AL,sr RS,ca ES,eu ES,gl ES,ga IE,cy GB,be BY,ka GE,hy AM,kk KZ,bs BA,af ZA,ur PK,bn BD,ta IN,te IN,ml IN,kn IN,mr IN,gu IN,pa IN,ms MY"
            .Split(',').ToDictionary(x => x.Split(' ')[0], x => x.Split(' ')[1]);

        public Places(string text)
        {
            foreach (var line in text.Split('\n').Select(l => l.TrimEnd('\r').Split('|')))
                switch (line[0])
                {
                    case "L": languages.Add(line[1]); break;
                    case "K": keyboards[line[1]] = line[2]; break;
                    case "Z": zones[line[1] + "|" + line[2]] = line[3]; break;
                    case "N": taken.Add(line[1]); break;
                }
        }

        /// <summary>"de-CH" becomes "de_CH.UTF-8". English when Linux doesn't know the language.</summary>
        public string Language(string windows)
        {
            var parts = (windows ?? "").Split('-', '_');
            var tongue = parts[0].ToLowerInvariant(); if (tongue == "no") tongue = "nb";
            var land = parts.Skip(1).LastOrDefault(p => p.Length == 2) ?? "";
            if (tongue == "zh" && land == "") land = parts.Any(p => p.Equals("Hant", StringComparison.OrdinalIgnoreCase)) ? "TW" : "CN";
            foreach (var guess in new[] { tongue + "_" + land.ToUpperInvariant(), usual.ContainsKey(tongue) ? tongue + "_" + usual[tongue] : "", tongue + "_" + tongue.ToUpperInvariant() })
                if (languages.Contains(guess)) return guess + ".UTF-8";
            return (languages.Where(l => l.StartsWith(tongue + "_")).OrderBy(l => l, StringComparer.Ordinal).FirstOrDefault() ?? "en_US") + ".UTF-8";
        }

        /// <summary>"00000407" becomes "de". An unknown one: the same language's usual keyboard, else the American one.</summary>
        public string Keyboard(string windows)
        {
            string found; windows = windows ?? "";
            if (keyboards.TryGetValue(windows, out found)) return found;
            return windows.Length == 8 && keyboards.TryGetValue("0000" + windows.Substring(4), out found) ? found : "us";
        }

        public string Zone(string windows, string land)
        {
            string found;
            return zones.TryGetValue(windows + "|" + land, out found) || zones.TryGetValue(windows + "|", out found) ? found : "Etc/UTC";
        }

        /// <summary>A name to sign in with, made from the person's own name.</summary>
        public string Account(string full)
        {
            var plain = new StringBuilder();
            foreach (var c in (full ?? "").Replace("ß", "ss").Replace("ø", "o").Replace("Ø", "o").Replace("ł", "l").Replace("Ł", "l").Replace("æ", "ae").Replace("Æ", "ae").Replace("đ", "d").Normalize(NormalizationForm.FormD))
                if (CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark) plain.Append(char.ToLowerInvariant(c));
            var first = plain.ToString().Split(new[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries).FirstOrDefault() ?? "";
            var name = new string(first.Where(c => c >= 'a' && c <= 'z' || c >= '0' && c <= '9' || c == '_' || c == '-').ToArray()).TrimStart('-', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9');
            if (name.Length > 24) name = name.Substring(0, 24);
            if (name.Length == 0) return "";
            return taken.Contains(name) ? name + "1" : name;
        }

        /// <summary>What is wrong with this name, or null.</summary>
        public string Wrong(string account)
        {
            if (string.IsNullOrEmpty(account)) return "Type a short name to sign in with.";
            if (account.Length > 31 || !(account[0] >= 'a' && account[0] <= 'z' || account[0] == '_') || account.Any(c => !(c >= 'a' && c <= 'z' || c >= '0' && c <= '9' || c == '_' || c == '-'))) return "Only small letters and digits, and a letter first.";
            return taken.Contains(account) ? "The system uses this name itself. Take another one." : null;
        }
    }
}
