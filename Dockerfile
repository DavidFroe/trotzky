# Trotzky — fully encapsulated: trotzky + claude-code in one image.
# The QuiteQue backend is NOT part of this image (separate, private repo);
# point TROTZKY_BACKEND at a running instance on your network.
FROM node:22-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv git ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && npm install -g @anthropic-ai/claude-code

COPY . /opt/trotzky-src
RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir /opt/trotzky-src

ENV PATH="/opt/venv/bin:${PATH}" \
    TROTZKY_HOME=/data
VOLUME /data
WORKDIR /work

COPY docker/entrypoint.sh /usr/local/bin/trotzky-entrypoint
RUN chmod +x /usr/local/bin/trotzky-entrypoint

ENTRYPOINT ["trotzky-entrypoint"]
CMD ["start"]
