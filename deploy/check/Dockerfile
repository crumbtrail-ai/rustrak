# Rustrak for a check of a change (.crumbtrail/scan.json): apps/server/Dockerfile, built the way we build on a desk, in a minute
# or two in place of ten, and with coverage on, so that the check knows which files its requests ran. Never deploy this one.
ARG FEATURES=postgres
FROM lukemathwalker/cargo-chef:0.1.78-rust-1.100-slim-bookworm@sha256:2d369d25cfee2af64a8352d62e8f27aac046a10868046a507549cbc40ac5bf1d AS chef
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/* \
    && rustup component add llvm-tools && mkdir /llvm \
    && cp "$(rustc --print sysroot)"/lib/rustlib/*/bin/llvm-cov "$(rustc --print sysroot)"/lib/rustlib/*/bin/llvm-profdata /llvm/ \
    && printf '#!/bin/sh\nexec "$@" -Cinstrument-coverage\n' > /llvm/with-coverage && chmod +x /llvm/with-coverage
ENV CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=1
WORKDIR /app

FROM chef AS planner
COPY apps/server/ .
RUN cargo chef prepare --recipe-path recipe.json

FROM chef AS builder
ARG FEATURES
COPY --from=planner /app/recipe.json recipe.json
COPY apps/server/.cargo .cargo
RUN cargo chef cook --locked --no-default-features --features ${FEATURES} --recipe-path recipe.json
COPY apps/server/ .
# Only our own crate is counted. What it compiled the last time is kept beside the layers.
RUN --mount=type=cache,target=/app/target/debug/incremental,sharing=private \
    RUSTC_WORKSPACE_WRAPPER=/llvm/with-coverage cargo build --locked --no-default-features --features ${FEATURES}

# The library the coverage tools need, in a stage of its own: the ones above stay as they were built.
FROM chef AS llvm
RUN mkdir /llvm/lib && cp "$(rustc --print sysroot)"/lib/libLLVM*.so* /llvm/lib/

FROM debian:12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgcc-s1 zlib1g && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=builder /app/target/debug/rustrak /app/rustrak
COPY --from=llvm /llvm /llvm
COPY --from=builder /app/src /app/src
COPY deploy/check/start.sh /app/start.sh
RUN mkdir -p /app/static /data/sourcemaps && chown -R 65532:65532 /app/static /data
ENV INGEST_DIR=/data/ingest RUSTRAK_PLUGINS_DIR=/data/plugins
EXPOSE 8080
USER 65532
CMD ["/app/start.sh"]
