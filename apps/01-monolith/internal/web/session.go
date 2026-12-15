package web

import (
	"crypto/rand"
	"net/http"
	"sync"
	"time"

	"architecture-practice/01-monolith/internal/library"
)

/*
このファイルは localhost 教材の合成利用者 session と、簡易な要求数の上限を管理する。

app.go の ServeHTTP が sessionFor / allow を呼び、chooseMember が selectActor で利用者を切り替える。
Cookie にはランダムな ID だけを持たせ、Actor・CSRF token・期限の正本はサーバーの map に置く。

複数の HTTP goroutine が同じ map を触るため mutex で読み書きを囲む。切替では古い ID を失効させ、
古い form の token を再利用させない。session と rate limit はメモリだけにあり、再起動で失われる。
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
	// 期限切れを先に捨て、未知 Cookie の繰返しで map が増え続けるのを防ぐ。128 件は教材用の暫定予算。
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

// setSessionCookie は権限を含めず、HttpOnly の session ID だけを Cookie へ設定する。
//
// 1 時間は session と揃えた暫定期限。SameSite だけに頼らず POST の CSRF も確認する。
// localhost HTTP 専用のため Secure は付けていない。外部公開用の認証 Cookie には転用しない。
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
//
// app 全体を 1 bucket とし、偽造できる IP header では分割しない。窓の境界では要求が集中し得る。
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
