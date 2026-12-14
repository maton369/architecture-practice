package web

import (
	"net/http/httptest"
	"testing"
	"time"

	"architecture-practice/01-monolith/internal/library"
)

func TestSessionRotationCannotResurrectInvalidatedSession(t *testing.T) {
	original := session{ID: "old", CSRF: "old-csrf", Expires: time.Now().Add(time.Hour)}
	sessions := sessions{entries: map[string]session{original.ID: original}}
	sessions.selectActor(httptest.NewRecorder(), original, library.Actor{MemberID: "alice", CanBorrow: true})
	sessions.selectActor(httptest.NewRecorder(), original, library.Actor{MemberID: "bob", CanBorrow: true})
	if len(sessions.entries) != 1 {
		t.Fatalf("replaying rotation left %d sessions; want 1", len(sessions.entries))
	}
}
