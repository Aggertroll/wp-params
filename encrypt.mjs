// Verschlüsselt klartext/params.json zu params.enc (AES-GCM, Schlüssel per PBKDF2 aus dem Passwort).
// Das GitHub-Token wird mit verschlüsselt in die Datei gelegt (die App braucht es zum Speichern).
// Passwort und Token werden hier eingetippt (unsichtbar), nie in Dateien oder Chat geschrieben.
// Aufruf:  node encrypt.mjs            (verweigert, wenn params.enc schon existiert; --force überschreibt)
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { webcrypto as crypto } from "node:crypto";
import readline from "node:readline";

const ITER = 1000000;
const REPO = "Aggertroll/wp-params";
if (existsSync("params.enc") && !process.argv.includes("--force")) {
  console.error("params.enc existiert schon. Es kann Änderungen aus der App enthalten. Abbruch. (--force überschreibt)");
  process.exit(1);
}
const data = JSON.parse(readFileSync("klartext/params.json", "utf8"));

function frage(text) {
  return new Promise(res => {
    const rl = readline.createInterface({ input: process.stdin, output: process.stdout, terminal: true });
    rl._writeToOutput = s => { if (s.includes(text)) process.stdout.write(s); };
    rl.question(text, a => { rl.close(); process.stdout.write("\n"); res(a.trim()); });
  });
}
const pw = await frage("Passwort (min. 8 Zeichen, Buchstaben+Ziffern): ");
if (pw.length < 8 || !/[A-Za-z]/.test(pw) || !/\d/.test(pw)) { console.error("Passwort zu schwach."); process.exit(1); }
if (pw !== await frage("Passwort wiederholen: ")) { console.error("Nicht gleich."); process.exit(1); }
const token = await frage("GitHub-Token (leer lassen = nur lesen): ");

const b64 = u => Buffer.from(u).toString("base64");
const salt = crypto.getRandomValues(new Uint8Array(16));
const iv = crypto.getRandomValues(new Uint8Array(12));
const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveKey"]);
const key = await crypto.subtle.deriveKey({ name: "PBKDF2", salt, iterations: ITER, hash: "SHA-256" },
  base, { name: "AES-GCM", length: 256 }, false, ["encrypt"]);
const klar = JSON.stringify({ repo: REPO, token, data });
const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, new TextEncoder().encode(klar));
writeFileSync("params.enc", JSON.stringify({ v: 1, iter: ITER, salt: b64(salt), iv: b64(iv), ct: b64(new Uint8Array(ct)) }));
console.log("params.enc geschrieben:", Object.keys(data.params).length, "Records.");
