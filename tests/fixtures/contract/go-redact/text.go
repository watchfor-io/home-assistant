// Package redact masks credentials in display text — a heartbeat ping
// body, a reason line, a sensor's name — before anyone sees it: by shape
// (user:pass@ in a URL, ?token=…, Bearer …, JWTs, well-known key formats, a
// heartbeat ping URL, a PEM private key), by name in free text
// (DB_PASSWORD=…, "password: …" at the start of a line, --token x,
// <Password>…</Password>), and by key inside JSON ({"password":"…"}, a
// "password": "…" pair quoted in text, escaped slashes as PHP writes them).
//
// One engine, three services: this file is byte-identical in
// alert-manager, alerting and writer (internal/redact/text.go), and its
// sha256 is pinned in the sensor-groups contract (MANIFEST.sha256,
// go-redact/text.go), so a copy edited alone fails CI. It returns exactly
// what www's lib/probes/redact.ts redactString returns for the shared
// cases (testdata/redact_cases.json, byte-identical with www and the
// prober). The prober's internal/redact holds the same rules split for
// probe results (embedded.go, redact.go); change all of them together.
//
// LATER: one shared Go module for this engine once there is a private
// module setup; until then the pinned copies.
package redact

import (
	"bytes"
	"encoding/base64"
	"encoding/json"
	"errors"
	"io"
	"net/url"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"unicode/utf8"
)

// Redacted replaces a credential — the marker the dashboard, the API and
// every notification show (www lib/probes/redact.ts REDACTED).
const Redacted = "•••••• redacted"

// PingURLRedacted replaces a heartbeat ping URL (its token is a secret).
const PingURLRedacted = "[ping URL redacted]"

// reportSchemaV1 marks a structured heartbeat report (www
// lib/heartbeat/report.ts): its items' names are display names.
const reportSchemaV1 = "watchfor.report/v1"

// textPattern is a credential shape inside free text and what replaces
// it ($1 keeps the surroundings: "Bearer ", the scheme and user of a URL).
// The pattern runs only when the text holds the literals it cannot match
// without (every one of all, one of any — letters only where the pattern
// is case-sensitive), so a plain name like "Kitchen leak" skips every
// regular expression.
type textPattern struct {
	re  *regexp.Regexp
	rep string
	all []string
	any []string
}

// mayMatch: the literals the pattern needs are all in s.
func (p textPattern) mayMatch(s string) bool {
	for _, lit := range p.all {
		if !strings.Contains(s, lit) {
			return false
		}
	}
	if len(p.any) == 0 {
		return true
	}
	for _, lit := range p.any {
		if strings.Contains(s, lit) {
			return true
		}
	}
	return false
}

// textPatterns are www's TEXT_PATTERNS (lib/probes/redact.ts).
var textPatterns = []textPattern{
	// user:password@ in a URL
	{re: regexp.MustCompile(`(?i)\b((?:https?|wss?|ftps?|sftp|ssh|redis|postgres(?:ql)?|mysql|mongodb(?:\+srv)?|amqps?)://[^/\s:@"']+):([^/\s@"']+)@`), rep: "${1}:" + Redacted + "@", all: []string{"://", "@"}},
	// ?token=… &api_key=… #access_token=… (also inside JSON-encoded strings)
	{re: regexp.MustCompile(`(?i)([?&#](?:access[_-]?token|refresh[_-]?token|id[_-]?token|x[_-]amz[_-]security[_-]token|security[_-]token|token|api[_-]?key|apikey|secret|client[_-]?secret|password|passwd|pwd|pw|pswd|auth|sig|signature|session(?:[_-]?id)?|jwt|code|key)=)[^&\s"'#\\]+`), rep: "${1}" + Redacted, all: []string{"="}, any: []string{"?", "&", "#"}},
	// Authorization-style credentials: "Bearer xxx", "Basic xxx", "Token xxx"
	{re: regexp.MustCompile(`\b(Bearer|Basic|Token|Digest)\s+[A-Za-z0-9\-._~+/=]{8,}`), rep: "${1} " + Redacted, any: []string{"Bearer", "Basic", "Token", "Digest"}},
	// Stored monitor credentials (enc:mc1:<kid>:<base64>)
	{re: regexp.MustCompile(`\benc:mc1:[A-Za-z0-9_-]{1,32}:[A-Za-z0-9+/=]+`), rep: "enc:mc1:" + Redacted, any: []string{"enc:mc1:"}},
	// JSON Web Tokens
	{re: regexp.MustCompile(`\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b`), rep: "jwt." + Redacted, any: []string{"eyJ"}},
	// Well-known key shapes: Stripe, GitHub, AWS access key ids, Slack,
	// Google, SendGrid, OpenAI/Anthropic
	{re: regexp.MustCompile(`\b(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{8,}\b`), rep: Redacted, any: []string{"_live_", "_test_"}},
	{re: regexp.MustCompile(`\bgh[pousr]_[A-Za-z0-9]{20,}\b`), rep: Redacted, any: []string{"ghp_", "gho_", "ghu_", "ghs_", "ghr_"}},
	{re: regexp.MustCompile(`\bAKIA[0-9A-Z]{16}\b`), rep: Redacted, any: []string{"AKIA"}},
	{re: regexp.MustCompile(`\bxox[abprs]-[A-Za-z0-9-]{10,}\b`), rep: Redacted, any: []string{"xox"}},
	{re: regexp.MustCompile(`\bAIza[0-9A-Za-z_-]{30,}\b`), rep: Redacted, any: []string{"AIza"}},
	{re: regexp.MustCompile(`\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\b`), rep: Redacted, any: []string{"SG."}},
	{re: regexp.MustCompile(`\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}\b`), rep: Redacted, any: []string{"sk-"}},
	// GitHub fine-grained, GitLab and npm tokens
	{re: regexp.MustCompile(`\bgithub_pat_[A-Za-z0-9_]{22,}`), rep: Redacted, any: []string{"github_pat_"}},
	{re: regexp.MustCompile(`\bglpat-[A-Za-z0-9_-]{20,}`), rep: Redacted, any: []string{"glpat-"}},
	{re: regexp.MustCompile(`\bnpm_[A-Za-z0-9]{36}\b`), rep: Redacted, any: []string{"npm_"}},
	// A heartbeat ping URL or path (/p/<token>, with or without the ingest
	// host, a /fail or /<code> suffix and a query): the token is the
	// monitor's secret. A token is always a UUID (www crypto.randomUUID),
	// so a /p/<slug> blog URL stays readable — www PING_URL_RE. A
	// structured report's strings mask any /p/<16+ token characters> on
	// top (the caller's rule: alerting, writer and alert-manager sensor
	// text, www REPORT_PING_PATH_RE).
	{re: regexp.MustCompile(`(?i)(?:https?://[^\s/"'<>]+)?/p/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?:/[A-Za-z0-9]{1,10})?(?:\?[^\s"'<>]*)?`), rep: PingURLRedacted, any: []string{"/p/", "/P/"}},
	// Incoming-webhook URLs: the path is the credential — anyone with it
	// can post to the channel.
	{re: regexp.MustCompile(`\b(hooks\.slack\.com/services/)[A-Za-z0-9_/-]+`), rep: "${1}" + Redacted, any: []string{"hooks.slack.com/services/"}},
	{re: regexp.MustCompile(`\b(discord(?:app)?\.com/api/webhooks/[0-9]+/)[A-Za-z0-9_-]+`), rep: "${1}" + Redacted, any: []string{"/api/webhooks/"}},
}

// Count is String with the number of values it masked (0: s came back
// unchanged).
func Count(s string) (string, int) {
	return maskString(s, 0)
}

// mayHoldSecret is the fast path for plain text ("Kitchen leak", "Living
// room sensor 12"): every rule needs one of these characters — @ = : . _
// - / " ' { [ \ < — or one of the words Bearer, Basic, Token, Digest,
// AKIA, AIza; text with none of them cannot match one, and one pass over
// its bytes replaces every other check.
func mayHoldSecret(s string) bool {
	upper := false
	for i := 0; i < len(s); i++ {
		switch s[i] {
		case '@', '=', ':', '.', '_', '-', '/', '"', '\'', '{', '[', '\\', '<':
			return true
		case 'A', 'B', 'D', 'T':
			upper = true
		}
	}
	if !upper {
		return false
	}
	for _, w := range []string{"Bearer", "Basic", "Token", "Digest", "AKIA", "AIza"} {
		if strings.Contains(s, w) {
			return true
		}
	}
	return false
}

const (
	// jsonMaxBytes: longer text is not parsed as JSON (the pair
	// rule still applies; the ingest keeps 10 KB of a body).
	jsonMaxBytes = 64 << 10
	// jsonMaxNesting: JSON nested deeper is treated as text —
	// checked by a linear scan before decoding, so `[[[[…` never reaches
	// the decoder or the walk.
	jsonMaxNesting = 32
	// walkMaxDepth: the walk's own limit (www MAX_DEPTH).
	walkMaxDepth = 64
)

// Words that make a JSON key a credential (www SENSITIVE_WORDS), matched
// against the key split into words (snake_case, kebab-case, camelCase).
var sensitiveWords = map[string]bool{
	"token": true, "tokens": true, "secret": true, "secrets": true,
	"password": true, "passwords": true, "passwd": true, "pwd": true, "pass": true,
	"authorization": true, "cookie": true, "cookies": true,
	"credential": true, "credentials": true, "apikey": true,
	"signature": true, "bearer": true, "jwt": true, "otp": true,
	"passphrase": true, "passcode": true, "sessionid": true, "apikeys": true,
	"pw": true, "pswd": true, "sshpass": true,
}

var sensitivePairs = [][2]string{
	{"api", "key"}, {"api", "keys"}, {"private", "key"}, {"private", "keys"},
	{"access", "key"}, {"access", "keys"}, {"secret", "key"}, {"secret", "keys"},
	{"signing", "key"}, {"encryption", "key"}, {"decryption", "key"},
	{"master", "key"}, {"session", "key"},
	{"session", "id"}, {"session", "token"}, {"client", "secret"},
	{"auth", "header"}, {"x", "auth"},
}

// sensitiveSuffixes: a credential word glued to the word before it,
// with no separator or case change to split on — dbpassword, DBPassword,
// authtoken, stripeapikey. Only unambiguous endings: "pass" (bypass,
// compass) and "key" (monkey, keystone) are not here.
var sensitiveSuffixes = []string{
	"password", "passwords", "passwd", "secret", "token", "apikey",
	"privatekey", "accesskey", "secretkey", "clientsecret",
	"credential", "credentials", "apikeys", "sessionid", "passphrase",
	"passcode", "signingkey", "encryptionkey", "masterkey",
}

var camel = regexp.MustCompile(`([a-z0-9])([A-Z])`)

// keyWords splits a key into lowercase ASCII words: camelCase
// boundaries, then every character that is not an ASCII letter or digit
// separates — non-ASCII letters too, exactly as www splits.
func keyWords(key string) []string {
	spaced := camel.ReplaceAllString(key, "$1 $2")
	fields := strings.FieldsFunc(strings.ToLower(spaced), func(r rune) bool {
		return (r < 'a' || r > 'z') && (r < '0' || r > '9')
	})
	// A word's trailing digits go (password1, dbPassword2, apiKey2).
	words := fields[:0]
	for _, w := range fields {
		if w = strings.TrimRight(w, "0123456789"); w != "" {
			words = append(words, w)
		}
	}
	return words
}

func credentialWord(w string) bool {
	if sensitiveWords[w] {
		return true
	}
	for _, s := range sensitiveSuffixes {
		if strings.HasSuffix(w, s) {
			return true
		}
	}
	return false
}

// sensitiveKey reports whether a JSON key names a credential.
func sensitiveKey(key string) bool {
	words := keyWords(key)
	for _, w := range words {
		if credentialWord(w) {
			return true
		}
	}
	for i := 0; i+1 < len(words); i++ {
		for _, p := range sensitivePairs {
			if words[i] == p[0] && words[i+1] == p[1] {
				return true
			}
		}
	}
	return false
}

// A key/value pair of JSON quoted as text — a body cut at the size limit,
// a log line around a JSON fragment: "password": "…". The value runs to
// its closing quote, or to the end of the text when a cut body ends
// inside it. The second form is the same pair escaped one level
// (\"token\":\"…\"), as JSON inside a JSON string reads as text.
var (
	jsonPairRe = regexp.MustCompile(`"((?:[^"\\\r\n]|\\.){1,100})"(\s*:\s*)"((?:[^"\\\r\n]|\\.)*)`)
	// the same pair single-quoted, as a Python dict prints: {'password': 'x'}
	singleQuotedPairRe = regexp.MustCompile(`'((?:[^'\\\r\n]|\\.){1,100})'(\s*:\s*)'((?:[^'\\\r\n]|\\.)*)`)
	escapedJSONPairRe  = regexp.MustCompile(`\\"([^"\\\r\n]{1,100})\\"(\s*:\s*)\\"((?:[^"\\\r\n]|\\[^"\r\n])*)`)
)

// nameEndWords: the last word of a name assigned in free text
// (DB_PASSWORD=…, "password: …") that makes its value a secret — and, in
// JSON, a number under it too. Stricter than a JSON key: the name must END
// in the credential, so token_count=5, password_min_length=8 and
// max_tokens=4096 stay readable; plurals (counts) and "pass" /
// "signature" (verdicts) are not here.
var nameEndWords = map[string]bool{
	"password": true, "passwd": true, "pwd": true, "secret": true,
	"token": true, "apikey": true, "apikeys": true, "credential": true,
	"credentials": true, "cookie": true, "jwt": true, "authorization": true,
	"otp": true, "passcode": true, "passphrase": true, "sessionid": true,
	"pw": true, "pswd": true, "sshpass": true,
}

// nameTails: whole names that end in no credential word but are one.
var nameTails = [][]string{{"secret", "key", "base"}}

// decodedName is a name in free text percent-decoded (a form body's
// pass%77ord), as decodeURIComponent does in www.
func decodedName(name string) string {
	if !strings.Contains(name, "%") {
		return name
	}
	if d, err := url.PathUnescape(name); err == nil && utf8.ValidString(d) {
		return d
	}
	return name
}

// credentialName reports whether a name assigned in free text holds a
// secret (DB_PASSWORD, apiKey, client_secret, Set-Cookie, session_id,
// SECRET_KEY_BASE).
func credentialName(name string) bool {
	words := keyWords(decodedName(name))
	if len(words) == 0 {
		return false
	}
	last := words[len(words)-1]
	if nameEndWords[last] {
		return true
	}
	for _, s := range sensitiveSuffixes {
		if strings.HasSuffix(last, s) {
			return true
		}
	}
	if len(words) >= 2 {
		prev := words[len(words)-2]
		for _, p := range sensitivePairs {
			if prev == p[0] && last == p[1] {
				return true
			}
		}
	}
	for _, t := range nameTails {
		if len(words) >= len(t) && slices.Equal(words[len(words)-len(t):], t) {
			return true
		}
	}
	return false
}

// isPinName: a PIN's name (pin, user_pin, pin_code, pincode). Its value is
// a secret only when it looks like one (pinValue), so {"pin": 13} — a
// GPIO pin — stays readable.
func isPinName(name string) bool {
	words := keyWords(decodedName(name))
	if len(words) == 0 {
		return false
	}
	last := words[len(words)-1]
	if last == "pin" || last == "pincode" {
		return true
	}
	return last == "code" && len(words) >= 2 && words[len(words)-2] == "pin"
}

var (
	pinValue = regexp.MustCompile(`^[0-9]{4,8}$`)
	// toggleValue: a switch, not a secret — "Set password=on for strict
	// mode", "password_reset: enabled", "otp: required".
	toggleValue = regexp.MustCompile(`(?i)^["']?(?:on|off|true|false|yes|no|enabled|disabled|required|optional|none|null)["']?$`)
	// validationRules: a Laravel validation rule list after PHP's => —
	// 'password' => 'required|min:8|confirmed' — and only when every |
	// segment is a known rule name (its :arguments allowed): 'password' =>
	// 'hunter|x' is a password.
	validationRules = jsRegexp(`^["']?` + laravelRule + `(?:\|` + laravelRule + `)+["']?$`)
	// tokenStatus: a token's state in a log line — "INFO token: refreshed"
	// — not the token: only after a log level, only for a name ending in
	// token, never one that also names a password, secret or key
	// ("token: expired" is masked).
	tokenStatus      = regexp.MustCompile(`(?i)^["']?(?:refreshed|expired|invalid|missing|revoked|valid|rotated|changed|updated|reset|unset|empty|hidden|ok|failed)["']?$`)
	logLevel         = regexp.MustCompile(`\b(?:TRACE|DEBUG|INFO|NOTICE|WARN|WARNING|ERROR|FATAL|CRIT|CRITICAL)\b`)
	notTokenOnlyWord = regexp.MustCompile(`pass|pwd|secret|key`)
)

const laravelRule = `(?:required|nullable|sometimes|string|confirmed|min|max|between|size|regex|email|current_password|password|letters|mixed|numbers|symbols|uncompromised|same|different|in|not_in|bail|filled|present|prohibited|exclude|exclude_if|exclude_unless|exclude_with|exclude_without)(?::[^|"'{S}]*)?`

func tokenStatusName(name string) bool {
	w := keyWords(decodedName(name))
	if len(w) == 0 || w[len(w)-1] != "token" {
		return false
	}
	for _, x := range w {
		if notTokenOnlyWord.MatchString(x) {
			return false
		}
	}
	return true
}

// secretAssignment: the value of a name in free text is a secret — judged
// by the name, and by what came before it (lead: a log level) and between
// it and the value (sep: PHP's =>).
func secretAssignment(name, value, lead, sep string) bool {
	if credentialName(name) {
		if toggleValue.MatchString(value) {
			return false
		}
		if strings.Contains(sep, "=>") && validationRules.MatchString(value) {
			return false
		}
		return !(logLevel.MatchString(lead) && tokenStatusName(name) && tokenStatus.MatchString(value))
	}
	return isPinName(name) && pinValue.MatchString(strings.Trim(value, `"'`))
}

// jsSpace is what \s matches in JavaScript; {S} in jsRegexp stands for it
// inside a character class, so these rules split text exactly as
// www lib/probes/redact.ts does.
const jsSpace = `\t\n\v\f\r \x{a0}\x{1680}\x{2000}-\x{200a}\x{2028}\x{2029}\x{202f}\x{205f}\x{3000}\x{feff}`

func jsRegexp(p string) *regexp.Regexp {
	return regexp.MustCompile(strings.ReplaceAll(p, "{S}", jsSpace))
}

// assignRule is one assignment pattern, compiled twice: from the start of
// the text, and — for a scan resumed inside it — without its "^"
// alternative, since a Go regexp run on s[pos:] would take pos for the
// start of the text where JavaScript's lastIndex does not.
type assignRule struct {
	first, rest *regexp.Regexp
}

func newAssignRule(pattern string) assignRule {
	return assignRule{
		first: jsRegexp(pattern),
		rest:  jsRegexp(strings.Replace(pattern, "(^|", "(", 1)),
	}
}

// A secret assigned by name in free text, the name judged by
// credentialName (or a PIN-shaped value under a PIN's name), the value a
// switch (on, false, enabled …) left as it is:
//   - env / INI / form / TOML / PHP style: DB_PASSWORD=x, API_KEY="x",
//     PASSWORD:=x, $env:DB_PASSWORD="x", "password" = "x",
//     'password' => 'x', --token=x, a form body's first field
//     (password=x&user=y), and every link of a chain — a=1;password=x,
//     user=bob,password=x, a connection string's Password=x;. An unquoted
//     value ends at ; or , so the next link is found where it ends; a
//     credential's mask then runs on to the value's real end (a blank, &,
//     a quote, < or >). Nothing is scanned twice. The name starts the text
//     or follows a blank or one of ; , ( [ ] { } " ' ` | > : — never ? & #
//     or a letter, so a URL's query is left to the ?token= rule and a
//     presigned URL's X-Amz-Credential stays as it is;
//   - command-line flags with the value after a blank (--password x), and
//     the password options of mysql (-px), sshpass (-p x), redis-cli
//     (-a x) and curl (-u user:x);
//   - YAML / header style at the start of a line (after indentation, a
//     timestamp, a log level, "- ", "> " quoting or a "[INFO]"-style
//     prefix): "password: x", "password:x", "X-Api-Key: x",
//     "Set-Cookie: sid=…" — to the end of the line, a " #" comment and
//     trailing blanks kept;
//   - object literals (Ruby, JavaScript, Python): { password: "x" },
//     {'password': 'x'}; XML elements: <Password>x</Password>.
//
// Quoted values keep their quotes; a value whose closing quote never
// comes (a cut body) is masked to its end. Not recognised (documented
// limitations): a YAML block scalar (password: |) or a value on the next
// line, a name after prose on the same line ("using password: x" —
// indistinguishable from "Forgot password: click here"), and look-alike
// letters (Cyrillic "а" in "pаssword"); PuTTY .ppk keys, a JWK's "d",
// CDATA sections, Python u” / b” strings, unquoted Ruby values,
// template literals, and syslog or klog line prefixes before a
// "password:". Mirrors ENV_ASSIGN_RE, HEADER_FLAG_RE,
// FLAG_ASSIGN_RE, YAML_ASSIGN_RE, OBJECT_PAIR_RE, XML_ELEMENT_RE and
// COMMAND_SECRET_RES in www lib/probes/redact.ts; every rule is linear.
const quotedValue = `"(?:[^"\\\r\n]|\\[^\n\r\x{2028}\x{2029}])*"?|'(?:[^'\\\r\n]|\\[^\n\r\x{2028}\x{2029}])*'?`

var (
	envAssign  = newAssignRule(`(^|[{S};,(\[\]{}"'\x60|>:])(-{0,2}["']?)([A-Za-z_][A-Za-z0-9_.%-]{0,100})(["']?[ \t]*(?:=>|:?=)[ \t]*)(` + quotedValue + `|[^{S}&"'<>=;,][^{S}&"'<>;,]*)`)
	flagAssign = newAssignRule(`(^|[{S};|(])(--?)([A-Za-z][A-Za-z0-9_-]{0,100})([ \t]+)(` + quotedValue + `|[^{S}"'-][^{S}]*)`)
	yamlAssign = newAssignRule(`(^|[\n\r\x{85}\x{2028}\x{2029}])([ \t]*(?:[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2})?(?:[.,][0-9]{1,9})?(?:Z|[+-][0-9]{2}:?[0-9]{2})?[ \t]+)?(?:(?:TRACE|DEBUG|INFO|NOTICE|WARN|WARNING|ERROR|FATAL|CRIT|CRITICAL):?[ \t]+)?(?:(?:>|\[[^\]\r\n]{0,40}\])[ \t]*)*(?:-[ \t]+)?["']?)([A-Za-z_][A-Za-z0-9_.%-]{0,100})(["']?[ \t]*:[ \t]*)(` + quotedValue + `|[^{S}"'#][^\r\n\x{85}\x{2028}\x{2029}]*)`)
	objectPair = newAssignRule(`([{,][ \t]*)()([A-Za-z_][A-Za-z0-9_]{0,100})(:[ \t]*)(` + quotedValue + `)`)
	// <Password>x</Password>, <wsse:Password Type="…">x</wsse:Password>:
	// one line, and only when the element's own closing tag follows the
	// text (so "Usage: login <username> <password>" and "expected <token>
	// but found EOF" stay as they are).
	xmlElement = newAssignRule(`(<)()([A-Za-z_][A-Za-z0-9_.:-]{0,100})((?:[ \t][^<>\r\n]{0,200})?>)([^<\r\n]+)`)
	// a request header given on the command line: curl / wget -H,
	// --header 'X-Api-Key: x', 'Authorization: x'
	headerFlag = newAssignRule(`(^|[ \t])(-H[ \t]*["']?|--header[ \t=]*["']?)([A-Za-z][A-Za-z0-9_-]{0,100})([ \t]*:[ \t]*)([^"'\r\n]+)`)
	// commandSecrets: a command's own password option, (everything kept)
	// (the secret), looked for only when the command's name is in the text.
	commandSecrets = []struct {
		command string
		re      *regexp.Regexp
	}{
		{"mysql", jsRegexp(`(\bmysql(?:dump|admin|import|show|check|slap|binlog|pump)?\b[^\r\n]{0,200}?[ \t]-p)([^{S}-][^{S}]*)`)},
		{"sshpass", jsRegexp(`(\bsshpass[ \t]+-p[ \t]*)([^{S}-][^{S}]*)`)},
		{"redis-cli", jsRegexp(`(\bredis-cli\b[^\r\n]{0,200}?[ \t](?:-a|--pass)[ \t]+)([^{S}-][^{S}]*)`)},
		{"curl", jsRegexp(`(\bcurl\b[^\r\n]{0,200}?[ \t](?:-u|--user)(?:[ \t]+|=)?["']?[^{S}:"']+:)([^{S}"']+)`)},
	}
	commentRe = regexp.MustCompile(`[ \t]#`)
)

// jsSpaceRune: r is one JavaScript's \s matches (jsSpace).
func jsSpaceRune(r rune) bool {
	switch r {
	case '\t', '\n', '\v', '\f', '\r', ' ', 0xa0, 0x1680, 0x2028, 0x2029, 0x202f, 0x205f, 0x3000, 0xfeff:
		return true
	}
	return r >= 0x2000 && r <= 0x200a
}

// valueEnd is where the value that starts before end really ends: on past
// ; and , (which end the value the pattern saw) to a blank, &, a quote, <
// or >.
func valueEnd(s string, end int) int {
	for end < len(s) {
		r, size := utf8.DecodeRuneInString(s[end:])
		if jsSpaceRune(r) || strings.ContainsRune(`&"'<>`, r) {
			break
		}
		end += size
	}
	return end
}

// maskAssigned is value with the secret part replaced: inside its
// quotes (after an opening quote that never closes), else up to a " #"
// comment and trailing blanks. ok is false when there is nothing to mask
// (empty, or already masked).
func maskAssigned(value string) (string, bool) {
	if strings.Contains(value, redactedDots) {
		return "", false
	}
	if value != "" && (value[0] == '"' || value[0] == '\'') {
		q := value[:1]
		closed := len(value) >= 2 && strings.HasSuffix(value, q)
		inner := value[1:]
		if closed {
			inner = value[1 : len(value)-1]
		}
		if inner == "" {
			return "", false
		}
		if closed {
			return q + Redacted + q, true
		}
		return q + Redacted, true
	}
	end := len(value)
	if loc := commentRe.FindStringIndex(value); loc != nil {
		end = loc[0]
	}
	for end > 0 {
		r, size := utf8.DecodeLastRuneInString(value[:end])
		if !jsSpaceRune(r) {
			break
		}
		end -= size
	}
	if end == 0 {
		return "", false
	}
	start := 0
	for start < end {
		r, size := utf8.DecodeRuneInString(value[start:])
		if !jsSpaceRune(r) {
			break
		}
		start += size
	}
	return value[:start] + Redacted + value[end:], true
}

// assignOpts: extend — a credential's unquoted value runs on past ; and ,
// (valueEnd); closingTag — mask only when </name> follows the value.
type assignOpts struct{ extend, closingTag bool }

// maskAssignments masks the value (the last group) of every match of rule
// whose name (group 3) holds a secret, in one pass.
func maskAssignments(s string, rule assignRule, o assignOpts, n *int) string {
	var b strings.Builder
	last, pos := 0, 0
	for pos <= len(s) {
		re := rule.first
		if pos > 0 {
			re = rule.rest
		}
		m := re.FindStringSubmatchIndex(s[pos:])
		if m == nil {
			break
		}
		for i := range m {
			if m[i] >= 0 {
				m[i] += pos
			}
		}
		vs, end := m[len(m)-2], m[len(m)-1]
		name := s[m[6]:m[7]]
		pos = m[1]
		if m[1] == m[0] { // never: every rule consumes; guards the loop
			pos++
		}
		if o.closingTag && !strings.HasPrefix(s[end:], "</"+name+">") {
			continue
		}
		if o.extend && vs < end && s[vs] != '"' && s[vs] != '\'' && credentialName(name) {
			end = valueEnd(s, end)
		}
		value := s[vs:end]
		if !secretAssignment(name, value, s[m[4]:m[5]], s[m[8]:m[9]]) {
			continue
		}
		pos = max(pos, end)
		masked, ok := maskAssigned(value)
		if !ok {
			continue
		}
		b.WriteString(s[last:vs])
		b.WriteString(masked)
		last = end
		*n++
	}
	if last == 0 {
		return s
	}
	b.WriteString(s[last:])
	return b.String()
}

// redactAssignments masks every secret assigned by name in s.
func redactAssignments(s string) (string, int) {
	n := 0
	if strings.Contains(s, "=") {
		s = maskAssignments(s, envAssign, assignOpts{extend: true}, &n)
	}
	if strings.Contains(s, "-") {
		s = maskAssignments(s, flagAssign, assignOpts{}, &n)
		if strings.Contains(s, "-H") || strings.Contains(s, "--header") {
			s = maskAssignments(s, headerFlag, assignOpts{}, &n)
		}
		for _, c := range commandSecrets {
			if !strings.Contains(s, c.command) {
				continue
			}
			re := c.re
			s = re.ReplaceAllStringFunc(s, func(m string) string {
				sm := re.FindStringSubmatch(m)
				if strings.Contains(sm[2], redactedDots) {
					return m
				}
				n++
				return sm[1] + Redacted
			})
		}
	}
	if strings.Contains(s, ":") {
		s = maskAssignments(s, yamlAssign, assignOpts{}, &n)
		if strings.ContainsAny(s, "{,") {
			s = maskAssignments(s, objectPair, assignOpts{}, &n)
		}
	}
	if strings.Contains(s, "</") {
		s = maskAssignments(s, xmlElement, assignOpts{closingTag: true}, &n)
	}
	return s, n
}

// redactedDots is the part of the mask a pattern can swallow.
const redactedDots = "••••••"

// maskSecrets masks credentials in text — sensitive JSON pairs first
// (a "password" value goes whole), then the shape patterns, then values
// assigned to a credential name — and returns how many it masked. A match
// that is already masked stays, so a second pass changes nothing.
func maskSecrets(s string) (string, int) {
	n := 0
	if strings.Contains(s, `"`) {
		s = maskPairs(s, jsonPairRe, &n)
		if strings.Contains(s, `\"`) {
			s = maskPairs(s, escapedJSONPairRe, &n)
		}
	}
	if strings.Contains(s, "'") {
		s = maskPairs(s, singleQuotedPairRe, &n)
	}
	for _, p := range textPatterns {
		if !p.mayMatch(s) {
			continue
		}
		s = p.re.ReplaceAllStringFunc(s, func(m string) string {
			if strings.Contains(m, "••••••") {
				return m
			}
			n++
			return p.re.ReplaceAllString(m, p.rep)
		})
	}
	s, k := redactPrivateKeys(s)
	n += k
	// Assignments last: a value a pattern above already masked in part
	// ("Authorization: Bearer ••••••") keeps what it shows.
	s, k = redactAssignments(s)
	return s, n + k
}

// dockerAuth: a Docker config's "auth", base64 of user:password.
func dockerAuth(key, value string) bool {
	if len(value) < 12 || len(value)%4 != 0 || !dockerAuthValue.MatchString(value) {
		return false
	}
	if w := keyWords(key); len(w) != 1 || w[0] != "auth" {
		return false
	}
	raw, err := base64.StdEncoding.DecodeString(value)
	return err == nil && bytes.IndexByte(raw, ':') >= 0
}

var dockerAuthValue = regexp.MustCompile(`^[A-Za-z0-9+/]+={0,2}$`)

// A PEM private key (RSA, EC, OPENSSH, ENCRYPTED …; a PGP PRIVATE KEY
// BLOCK; labels in any case): the text between its BEGIN and END lines
// goes (to the end of the text when a cut body has no END line). One pass:
// each block is searched for its END once, and the scan goes on after it.
var (
	pemBeginRe   = regexp.MustCompile(`(?i)-----BEGIN (?:[A-Za-z0-9]+ ){0,4}PRIVATE KEY(?: BLOCK)?-----`)
	pemEndRe     = regexp.MustCompile(`(?i)-----END (?:[A-Za-z0-9]+ ){0,4}PRIVATE KEY(?: BLOCK)?-----`)
	privateKeyRe = regexp.MustCompile(`(?i)private key`)
)

func redactPrivateKeys(s string) (string, int) {
	// Every block starts with "-----BEGIN": without the dashes there is
	// none, and the case-insensitive search is skipped.
	if !strings.Contains(s, "-----") || !privateKeyRe.MatchString(s) {
		return s, 0
	}
	var b strings.Builder
	n, last, pos := 0, 0, 0
	for pos < len(s) {
		m := pemBeginRe.FindStringIndex(s[pos:])
		if m == nil {
			break
		}
		bodyStart := pos + m[1]
		bodyEnd := len(s)
		pos = len(s)
		if e := pemEndRe.FindStringIndex(s[bodyStart:]); e != nil {
			bodyEnd = bodyStart + e[0]
			pos = bodyStart + e[1]
		}
		body := s[bodyStart:bodyEnd]
		if strings.Contains(body, redactedDots) || strings.TrimFunc(body, jsSpaceRune) == "" {
			continue
		}
		lead := len(body) - len(strings.TrimLeftFunc(body, jsSpaceRune))
		trail := len(body) - len(strings.TrimRightFunc(body, jsSpaceRune))
		b.WriteString(s[last:bodyStart])
		b.WriteString(body[:lead])
		b.WriteString(Redacted)
		b.WriteString(body[len(body)-trail:])
		last = bodyEnd
		n++
	}
	if last == 0 {
		return s, n
	}
	b.WriteString(s[last:])
	return b.String(), n
}

func maskPairs(s string, re *regexp.Regexp, n *int) string {
	matches := re.FindAllStringSubmatchIndex(s, -1)
	if matches == nil {
		return s
	}
	var b strings.Builder
	last := 0
	for _, m := range matches {
		key, value := decodedJSONKey(s[m[2]:m[3]]), s[m[6]:m[7]]
		if value == "" || value == Redacted {
			continue
		}
		if !sensitiveKey(key) && !(isPinName(key) && pinValue.MatchString(value)) && !dockerAuth(key, value) {
			continue
		}
		b.WriteString(s[last:m[6]])
		b.WriteString(Redacted)
		last = m[7]
		*n++
	}
	if last == 0 {
		return s
	}
	b.WriteString(s[last:])
	return b.String()
}

// decodedJSONKey is a key as JSON spells it, decoded
// ("p\u0061ssword").
func decodedJSONKey(key string) string {
	if !strings.Contains(key, `\`) {
		return key
	}
	var out string
	if err := json.Unmarshal([]byte(`"`+key+`"`), &out); err != nil {
		return key
	}
	return out
}

// maskTextUnescaped is maskSecrets, and when s has JSON's
// escaped slashes, maskSecrets again over it with plain slashes
// (the URL patterns need them). That reading is returned only when it
// masked something; text with nothing to mask stays as it was.
func maskTextUnescaped(s string) (string, int) {
	if strings.Contains(s, `\/`) {
		if out, n := maskSecrets(strings.ReplaceAll(s, `\/`, "/")); n > 0 {
			return out, n
		}
	}
	return maskSecrets(s)
}

// String masks one display string: a JSON object or array by
// key and by value (maskJSON), anything else as text.
func String(s string) string {
	out, _ := maskString(s, 0)
	return out
}

func maskString(s string, depth int) (string, int) {
	if !mayHoldSecret(s) {
		return s, 0
	}
	if out, n, ok := maskJSON(s, depth); ok {
		return out, n
	}
	return maskTextUnescaped(s)
}

// maskJSON applies the key rule inside text that is a whole JSON
// object or array: it is decoded (key order and numbers as written) and
// walked, so {"password":"…","db":{"api_key":"…"}} loses both values and
// the shape patterns see decoded values. It returns s unchanged when
// nothing was masked, else the cleaned document as compact JSON. ok is
// false when s is not a JSON object or array — too long, nested too
// deep, or not valid JSON (a body cut at the size limit) — and the caller
// treats it as text.
func maskJSON(s string, depth int) (out string, n int, ok bool) {
	if len(s) > jsonMaxBytes || !looksLikeJSON(s) {
		return "", 0, false
	}
	nest := jsonNesting(s, jsonMaxNesting)
	if nest < 0 || depth+1+nest > walkMaxDepth {
		return "", 0, false
	}
	v, err := decodeJSON(s)
	if err != nil {
		return "", 0, false
	}
	// A structured report's item `name` is what the item is called ("API
	// token expiry"), not a header or variable name: its `value` is a
	// reading, so the {name, value} rule is off inside one.
	cleaned := walkJSON(v, "", depth+1, &n, !isReportDocument(v), underNone)
	// Nothing masked by key — but decodeJSON keeps only the last of a
	// duplicated key, as JSON.parse does in www ({"password":"S",
	// "password":null}), so what it dropped was never walked: the text
	// rules go over the whole string instead (ok=false sends it there).
	if n == 0 {
		return "", 0, false
	}
	out = encodeJSON(cleaned)
	// Everything counted was already masked: nothing changed — the same
	// text pass.
	if orig, err := decodeJSON(s); err == nil && encodeJSON(orig) == out {
		return "", 0, false
	}
	return out, n, true
}

func isReportDocument(v any) bool {
	o, ok := v.(*object)
	if !ok {
		return false
	}
	schema, _ := o.get("schema").(string)
	return schema == reportSchemaV1
}

// What an enclosing credential key covers.
const (
	underNone    = 0
	underStrings = 1 // the key names a credential anywhere
	underAll     = 2 // strings and numbers: it ends in one
)

// walkJSON: under a credential key the whole value goes — every
// string below it ({"secrets":{"db":"x"}}), and numbers too when the key
// ends in the credential ({"password":12345678}, not {"token_count":3});
// booleans and null stay. {name, value} pairs are judged by the name
// (namePairs); every other string — and every key — goes through the text
// rules, and a string that is JSON in turn is walked.
func walkJSON(v any, key string, depth int, n *int, namePairs bool, under int) any {
	if depth > walkMaxDepth {
		return v
	}
	secretKey := key != "" && sensitiveKey(key)
	covers := under
	if secretKey {
		own := underStrings
		if credentialName(key) {
			own = underAll
		}
		covers = max(covers, own)
	}
	// A PIN: only a value shaped like one ({"pin": 4321}, not GPIO pin 13).
	if key != "" && isPinName(key) {
		switch x := v.(type) {
		case string:
			if pinValue.MatchString(x) {
				*n++
				return Redacted
			}
		case json.Number:
			if pinValue.MatchString(x.String()) {
				*n++
				return Redacted
			}
		}
	}
	switch x := v.(type) {
	case string:
		if (covers != underNone && x != "") || (key != "" && dockerAuth(key, x)) {
			*n++
			return Redacted
		}
		if binaryBlob(key, x) {
			return x
		}
		out, k := maskString(x, depth)
		*n += k
		return out
	case json.Number:
		if covers == underAll {
			*n++
			return Redacted
		}
		return x
	case []any:
		for i := range x {
			x[i] = walkJSON(x[i], key, depth+1, n, namePairs, covers)
		}
		return x
	case *object:
		pairName := ""
		if namePairs {
			for _, k := range []string{"name", "key", "header"} {
				if s, ok := x.get(k).(string); ok {
					pairName = s
					break
				}
			}
		}
		for i, k := range x.keys {
			masked, c := maskSecrets(k)
			*n += c
			x.keys[i] = masked
			if k == "value" && pairName != "" {
				if s, ok := x.vals[i].(string); ok && s != "" && sensitiveKey(pairName) {
					*n++
					x.vals[i] = Redacted
					continue
				}
			}
			x.vals[i] = walkJSON(x.vals[i], masked, depth+1, n, namePairs, covers)
		}
		return x
	}
	return v
}

var base64Body = regexp.MustCompile(`^[A-Za-z0-9+/]{64,}={0,2}$`)

// binaryBlob: bytes dressed as text — never searched, never edited.
func binaryBlob(key, s string) bool {
	if strings.HasSuffix(strings.ToLower(key), "base64") && len(s) > 16 {
		return true
	}
	return len(s) >= 256 && base64Body.MatchString(s)
}

// looksLikeJSON: the first character that is not whitespace starts
// an object or an array.
func looksLikeJSON(s string) bool {
	for i := 0; i < len(s); i++ {
		switch s[i] {
		case ' ', '\t', '\n', '\r':
			continue
		case '{', '[':
			return true
		default:
			return false
		}
	}
	return false
}

// jsonNesting is how deep {…} / […] nest in JSON text — brackets
// inside strings (and escaped quotes) don't count — or -1 once deeper
// than max. One pass, nothing allocated.
func jsonNesting(s string, max int) int {
	depth, deepest := 0, 0
	inString, escaped := false, false
	for i := 0; i < len(s); i++ {
		c := s[i]
		switch {
		case inString:
			switch {
			case escaped:
				escaped = false
			case c == '\\':
				escaped = true
			case c == '"':
				inString = false
			}
		case c == '"':
			inString = true
		case c == '{' || c == '[':
			depth++
			if depth > max {
				return -1
			}
			if depth > deepest {
				deepest = depth
			}
		case c == '}' || c == ']':
			depth--
		}
	}
	return deepest
}

// object is a JSON object with its keys in document order (a map
// would sort them, and a quoted body must read as the job wrote it).
type object struct {
	keys []string
	vals []any
}

// get is the value of key k (the last one, as JSON.parse keeps), or nil.
func (o *object) get(k string) any {
	for i := len(o.keys) - 1; i >= 0; i-- {
		if o.keys[i] == k {
			return o.vals[i]
		}
	}
	return nil
}

var errNotJSON = errors.New("not a single JSON value")

// decodeJSON decodes exactly one JSON value (nothing after it) into
// *object / []any / string / json.Number / bool / nil.
func decodeJSON(s string) (any, error) {
	dec := json.NewDecoder(strings.NewReader(s))
	dec.UseNumber()
	v, err := decodeValue(dec)
	if err != nil {
		return nil, err
	}
	if _, err := dec.Token(); err != io.EOF {
		return nil, errNotJSON
	}
	return v, nil
}

func decodeValue(dec *json.Decoder) (any, error) {
	tok, err := dec.Token()
	if err != nil {
		return nil, err
	}
	d, isDelim := tok.(json.Delim)
	if !isDelim {
		return tok, nil
	}
	switch d {
	case '{':
		o := &object{}
		for dec.More() {
			kt, err := dec.Token()
			if err != nil {
				return nil, err
			}
			k, ok := kt.(string)
			if !ok {
				return nil, errNotJSON
			}
			v, err := decodeValue(dec)
			if err != nil {
				return nil, err
			}
			// As JSON.parse: a repeated key keeps its first place and its
			// last value.
			if i := slices.Index(o.keys, k); i >= 0 {
				o.vals[i] = v
				continue
			}
			o.keys = append(o.keys, k)
			o.vals = append(o.vals, v)
		}
		if _, err := dec.Token(); err != nil {
			return nil, err
		}
		return o, nil
	case '[':
		arr := []any{}
		for dec.More() {
			v, err := decodeValue(dec)
			if err != nil {
				return nil, err
			}
			arr = append(arr, v)
		}
		if _, err := dec.Token(); err != nil {
			return nil, err
		}
		return arr, nil
	}
	return nil, errNotJSON
}

// encodeJSON writes v compactly, keys in order, numbers as written,
// and <, >, & as themselves (every channel escapes for its own markup).
func encodeJSON(v any) string {
	var b bytes.Buffer
	encodeValue(&b, v)
	return b.String()
}

func encodeValue(b *bytes.Buffer, v any) {
	switch x := v.(type) {
	case *object:
		b.WriteByte('{')
		for i, idx := range jsKeyOrder(x.keys) {
			if i > 0 {
				b.WriteByte(',')
			}
			encodeString(b, x.keys[idx])
			b.WriteByte(':')
			encodeValue(b, x.vals[idx])
		}
		b.WriteByte('}')
	case []any:
		b.WriteByte('[')
		for i, e := range x {
			if i > 0 {
				b.WriteByte(',')
			}
			encodeValue(b, e)
		}
		b.WriteByte(']')
	case string:
		encodeString(b, x)
	case json.Number:
		b.WriteString(x.String())
	case bool:
		if x {
			b.WriteString("true")
		} else {
			b.WriteString("false")
		}
	default: // nil — decodeJSON produces nothing else
		b.WriteString("null")
	}
}

// jsKeyOrder is the order a JavaScript object lists its keys in:
// array indices ("0", "17") first, ascending, then the others as inserted
// — what JSON.stringify writes in www.
func jsKeyOrder(keys []string) []int {
	order := make([]int, 0, len(keys))
	var idx []int
	for i, k := range keys {
		if arrayIndex(k) {
			idx = append(idx, i)
		} else {
			order = append(order, i)
		}
	}
	if len(idx) == 0 {
		return order
	}
	slices.SortStableFunc(idx, func(a, b int) int {
		x, _ := strconv.ParseUint(keys[a], 10, 32)
		y, _ := strconv.ParseUint(keys[b], 10, 32)
		return int(int64(x) - int64(y))
	})
	return append(idx, order...)
}

// arrayIndex: a canonical decimal below 2^32-1, as ECMAScript
// defines.
func arrayIndex(k string) bool {
	if k == "" || len(k) > 10 || (len(k) > 1 && k[0] == '0') {
		return false
	}
	v, err := strconv.ParseUint(k, 10, 64)
	return err == nil && v < 1<<32-1
}

// encodeString writes s as JSON.stringify does: quote, backslash
// and control characters escaped (\b \f \n \r \t, else \u00xx),
// everything else — <, >, &, U+2028 — as itself (every channel escapes
// for its own markup).
func encodeString(b *bytes.Buffer, s string) {
	const hex = "0123456789abcdef"
	b.WriteByte('"')
	for i := 0; i < len(s); {
		r, size := utf8.DecodeRuneInString(s[i:])
		switch {
		case r == '"':
			b.WriteString(`\"`)
		case r == '\\':
			b.WriteString(`\\`)
		case r == '\b':
			b.WriteString(`\b`)
		case r == '\f':
			b.WriteString(`\f`)
		case r == '\n':
			b.WriteString(`\n`)
		case r == '\r':
			b.WriteString(`\r`)
		case r == '\t':
			b.WriteString(`\t`)
		case r < 0x20:
			b.WriteString(`\u00`)
			b.WriteByte(hex[r>>4])
			b.WriteByte(hex[r&0xf])
		default:
			b.WriteString(s[i : i+size])
		}
		i += size
	}
	b.WriteByte('"')
}
