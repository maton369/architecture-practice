# digest で固定した toolchain でビルドし、実行イメージには静的バイナリと空の data directory だけを入れる。
FROM golang:1.26.12-bookworm@sha256:3b99e9aac875be108f84977411858dff8155b1ee26f154a4c025139f7b3353ff AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/library ./cmd/library \
    && mkdir /out/data && chown 65532:65532 /out/data

# scratch には shell や package manager がない。非 root で実行し、書込先は data directory に限る。
FROM scratch
COPY --from=build /out/library /library
COPY --from=build --chown=65532:65532 /out/data /data
USER 65532:65532
ENV HTTP_BIND=0.0.0.0:8080 DATA_DIR=/data
EXPOSE 8080
ENTRYPOINT ["/library"]
