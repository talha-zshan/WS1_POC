# Premade WS1 sandbox image (PRD §9.2): fixed contents, no dynamic dependency
# resolution at run time. Build it once before running the deep agent:
#
#   docker build -t ws1-sandbox:latest sandbox/
#
# The container is always run with --network none, all Linux capabilities
# dropped, and no-new-privileges (see chatbot/tools/sandbox.py DockerRunner), so
# it is a zero-blast-radius execution surface: it can run and test generated code
# but cannot reach the network or change any real system.
FROM python:3.12-slim

# Run as an unprivileged user — defence in depth alongside the run-time hardening.
RUN useradd --create-home --uid 10001 sandbox
USER sandbox

WORKDIR /workspace
