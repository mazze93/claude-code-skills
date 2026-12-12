# harvest-moon sandbox image: somewhere to run specimen code that has no
# network, no privileges and nothing of ours to read.
#
# Derived from templates/secure-container-template (MAX): its fixed non-root
# user (uid/gid 10001, nologin) and OCI labels are kept. Its service layer
# (gunicorn, EXPOSE, HEALTHCHECK, pip install) is dropped: a sandbox serves
# nothing and installs nothing. Unlike the template, the base is pinned by
# digest, so a rebuild can't silently change what runs underneath.
#
# Python 3.11 to match Ableton Live 12's embedded interpreter.
# No `# syntax=` line: that would pull an unpinned frontend image at build time.
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

LABEL org.opencontainers.image.title="harvest-moon-sandbox" \
      org.opencontainers.image.description="Offline, unprivileged runner for harvest-moon probes against quarantined specimens." \
      org.opencontainers.image.source="https://github.com/mazze93/claude-code-skills"

# Remove the package installer: nothing inside should be able to fetch code,
# and with --network none it couldn't anyway. Belt and braces.
RUN python3 -m pip uninstall -y -q pip setuptools wheel \
 && rm -rf /usr/local/bin/pip* /root/.cache \
 && ! python3 -c "import pip" 2>/dev/null \
 && groupadd --gid 10001 sandbox \
 && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent \
            --shell /usr/sbin/nologin sandbox

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp

USER 10001:10001
WORKDIR /tmp
