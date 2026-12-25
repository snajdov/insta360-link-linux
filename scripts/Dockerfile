ARG BASE=debian:bookworm-slim
FROM ${BASE} AS dependencies
COPY scripts/dependencies.sh /tmp/dependencies.sh
RUN if command -v pacman >/dev/null; then pacman -Syu --noconfirm; fi && /tmp/dependencies.sh --yes
FROM dependencies AS test
RUN useradd -m tester
USER tester
WORKDIR /home/tester
COPY --chown=tester:tester [".", "/home/tester/Link Controller/"]
WORKDIR /home/tester/Link Controller
RUN scripts/smoke.sh && make test
