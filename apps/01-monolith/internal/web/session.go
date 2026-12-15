package web

import (
	"crypto/rand"
	"net/http"
	"sync"
	"time"

	"architecture-practice/01-monolith/internal/library"
)

// session はcookie IDで参照するserver-side stateとfixture actorの期限を保持する。
type session struct {
	ID      string
	CSRF    string
	Actor   library.Actor
	Expires time.Time
}

// sessions はsession mapへの同時アクセスを直列化する。
type sessions struct {
	mu      sync.Mutex
	entries map[string]session
}

// sessionFor は期限切れを除去し、cookieに対応するserver-side sessionを返す。
// session数を128件に制限し、client側の値をactor情報として信頼しない。
func (s *sessions) sessionFor(w http.ResponseWriter, r *http.Request) (session, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	now := time.Now()
	for id, entry := range s.entries {
		if !entry.Expires.After(now) {
			delete(s.entries, id)
		}
	}
	if cookie, err := r.Cookie("library_session"); err == nil {
		if entry, ok := s.entries[cookie.Value]; ok {
			return entry, true
		}
	}
	if len(s.entries) >= 128 {
		return session{}, false
	}
	entry := session{ID: rand.Text(), CSRF: rand.Text(), Expires: now.Add(time.Hour)}
	s.entries[entry.ID] = entry
	setSessionCookie(w, entry)
	return entry, true
}

// selectActor は旧sessionを無効化して新しいCSRF token付きactor sessionへ切り替える。
func (s *sessions) selectActor(w http.ResponseWriter, current session, actor library.Actor) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	previous, exists := s.entries[current.ID]
	if !exists || !previous.Expires.After(time.Now()) {
		return false
	}
	delete(s.entries, current.ID)
	entry := session{ID: rand.Text(), CSRF: rand.Text(), Actor: actor, Expires: time.Now().Add(time.Hour)}
	s.entries[entry.ID] = entry
	setSessionCookie(w, entry)
	return true
}

// setSessionCookie はHttpOnlyかつSameSite Strictのfixture session cookieを設定する。
func setSessionCookie(w http.ResponseWriter, entry session) {
	http.SetCookie(w, &http.Cookie{Name: "library_session", Value: entry.ID, Path: "/", MaxAge: 3600, HttpOnly: true, SameSite: http.SameSiteStrictMode})
}

// limiter は固定window内のrequest数をmutexで保護して数える。
type limiter struct {
	mu       sync.Mutex
	begin    time.Time
	requests int
	maximum  int
}

// allow は1分windowのrequest上限を適用し、超過分を拒否する。
func (l *limiter) allow() bool {
	l.mu.Lock()
	defer l.mu.Unlock()
	now := time.Now()
	if now.Sub(l.begin) >= time.Minute {
		l.begin = now
		l.requests = 0
	}
	l.requests++
	return l.requests <= l.maximum
}
