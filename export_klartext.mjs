// Entschlüsselt params.enc und schreibt NUR die Daten (ohne GitHub-Token) nach klartext/params_aktuell.json.
// Nur lesend: params.enc wird nicht verändert. klartext/ ist per .gitignore vom Repo ausgeschlossen.
// Passwort wird unsichtbar eingetippt, nie in Dateien oder Chat geschrieben.
// Aufruf:  node export_klartext.mjs
import { readFileSync, writeFileSync, chmodSync } from "node:fs";
import { webcrypto as crypto } from "node:crypto";
import readline from "node:readline";
import { execSync } from "node:child_process";

function frage(text) {
  return new Promise(res => {
    const rl = readline.createInterface({ input: process.stdin, output: process.stdout, terminal: true });
    rl._writeToOutput = s => { if (s.includes(text)) process.stdout.write(s); };
    rl.question(text, a => { rl.close(); process.stdout.write("\n"); res(a.trim()); });
  });
}
// Erst den neuesten Stand von GitHub holen (nur Vorspulen). Bei Fehler (z. B. lokale Änderungen) Abbruch statt veralteter Daten.
try {
  const out = execSync("git pull --ff-only", { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trim();
  console.log("git pull:", out.split("\n").pop());
} catch (e) {
  console.error("git pull fehlgeschlagen, Export abgebrochen:\n" + (e.stderr || e.message));
  process.exit(1);
}
const f = JSON.parse(readFileSync("params.enc", "utf8"));
const unb64 = s => new Uint8Array(Buffer.from(s, "base64"));
const pw = await frage("Passwort: ");
const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveKey"]);
const key = await crypto.subtle.deriveKey({ name: "PBKDF2", salt: unb64(f.salt), iterations: f.iter, hash: "SHA-256" },
  base, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
let klar;
try {
  klar = await crypto.subtle.decrypt({ name: "AES-GCM", iv: unb64(f.iv) }, key, unb64(f.ct));
} catch { console.error("Falsches Passwort oder beschädigte Datei."); process.exit(1); }
const obj = JSON.parse(new TextDecoder().decode(klar));
writeFileSync("klartext/params_aktuell.json", JSON.stringify(obj.data));
chmodSync("klartext/params_aktuell.json", 0o600);
console.log("klartext/params_aktuell.json geschrieben:", obj.data.params.length, "Records (ohne Token).");
