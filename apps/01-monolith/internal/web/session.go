package web

import (
	"crypto/rand"
	"net/http"
	"sync"
	"time"

	"architecture-practice/01-monolith/internal/library"
)

/*
合成利用者の server-side session と、教材内の簡易リクエスト上限を管理する。

Cookie はランダムな session ID だけを持ち、権限の正本はサーバー側の session entry に置く。
*/

// session は利用者権限をserver-sideで保持し、CSRFと有効期限を結び付ける。
type session struct {
	ID      string
	CSRF    string
	Actor   library.Actor
	Expires time.Time
}

// sessions はsession mapをmutexで保護し、同時request間の更新を直列化する。
type sessions struct {
	mu      sync.Mutex
	entries map[string]session
}

// sessionFor は匿名・選択済みのセッション数を制限し、Cookie からサーバー状態を引く。
//
// 利用者情報はサーバー側で管理し、クライアント送信値を認可の根拠にしない。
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

// selectActor は利用者切替時に古い session を失効させ、新しい CSRF token を発行する。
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

// setSessionCookie は権限を含めず、HttpOnlyのsession IDだけをcookieへ設定する。
func setSessionCookie(w http.ResponseWriter, entry session) {
	http.SetCookie(w, &http.Cookie{Name: "library_session", Value: entry.ID, Path: "/", MaxAge: 3600, HttpOnly: true, SameSite: http.SameSiteStrictMode})
}

// limiter は固定window内のrequest数を同期して数える。
type limiter struct {
	mu       sync.Mutex
	begin    time.Time
	requests int
	maximum  int
}

// allow は固定 1 分窓ごとの要求数を mutex で保護しながら判定する。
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
