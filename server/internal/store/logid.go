package store

import (
	"crypto/sha256"
	"encoding/hex"
	"strings"
)

// A character's token is its whole credential, and it is part of a bank's and
// a hold's row id. Logs are shipped and kept, so neither is ever printed
// (issue #259): LogID and LogKey stand in, the same for the same character, so
// lines can still be matched up.

// LogID names a character in a log line without giving away the token.
func LogID(token string) string {
	sum := sha256.Sum256([]byte("log:" + token))
	return "c_" + hex.EncodeToString(sum[:5])
}

// LogKey is a storage row's id for a log line: a bank's or a hold's with its
// owner's token replaced, any other as it is.
func LogKey(id string) string {
	if token, ok := strings.CutPrefix(id, "bank:"); ok {
		return "bank:" + LogID(token)
	}
	if rest, ok := strings.CutPrefix(id, "cargo:"); ok {
		if i := strings.LastIndexByte(rest, ':'); i >= 0 {
			return "cargo:" + LogID(rest[:i]) + rest[i:]
		}
		return "cargo:" + LogID(rest)
	}
	return id
}
