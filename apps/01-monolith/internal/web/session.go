package web

import (
	"crypto/rand"
	"net/http"
	"sync"
	"time"

	"architecture-practice/01-monolith/internal/library"
)

type session struct {
	ID      string
	CSRF    string
	Actor   library.Actor
	Expires time.Time
}
type sessions struct {
	mu      sync.Mutex
	entries map[string]session
}

// sessionFor bounds anonymous fixture sessions as well as selected members. A
// cookie identifies server state; the client never supplies an authoritative actor.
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

func setSessionCookie(w http.ResponseWriter, entry session) {
	http.SetCookie(w, &http.Cookie{Name: "library_session", Value: entry.ID, Path: "/", MaxAge: 3600, HttpOnly: true, SameSite: http.SameSiteStrictMode})
}

type limiter struct {
	mu       sync.Mutex
	begin    time.Time
	requests int
	maximum  int
}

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
