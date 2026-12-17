# 全stageで同じRustを使い、cargo-chefで依存buildだけをcacheする。
FROM rust:1.100.1-bookworm@sha256:e8e9a26557403bec5a37ba8b0c3f57ec0992f984ade7dee820071ab418a86b85 AS chef
WORKDIR /src
COPY apps/03-modular-monolith/tools.lock.json ./
COPY apps/03-modular-monolith/scripts/install_tools.py scripts/install_tools.py
RUN python3 scripts/install_tools.py

FROM chef AS planner
COPY apps/03-modular-monolith/ ./
RUN cargo chef prepare --recipe-path recipe.json

FROM chef AS builder
COPY --from=planner /src/recipe.json recipe.json
RUN cargo chef cook --release --locked --recipe-path recipe.json
COPY apps/03-modular-monolith/ ./
RUN cargo build --release --locked -p lab-web --bin commerce \
    && mkdir -p /out/data && chown 65532:65532 /out/data

# bundled SQLiteはglibcとlinkする。scratchへ誤って移さない。
FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
COPY --from=builder /src/target/release/commerce /commerce
COPY --from=builder --chown=65532:65532 /out/data /data
USER 65532:65532
ENV HTTP_BIND=0.0.0.0:8080 DATA_DIR=/data
EXPOSE 8080
ENTRYPOINT ["/commerce"]
