ARG SCIENCE_NFCORE_BASE=nfcore/tools:4.1.0@sha256:39d1e36d62fb834faff31dd2ec7d47ad3450115cd0d99fc9cc2f1b88869b32ed
FROM docker:28.0.4-cli@sha256:2bccc79fc5fed23d876bf244fa5fbe78c54bf6b6145a9483604306fd797237d5 AS docker_cli
FROM ${SCIENCE_NFCORE_BASE}
LABEL science.nfcore.runtime="1" science.nfcore.recipe="0.10.0-dev.4"
COPY --from=docker_cli /usr/local/bin/docker /usr/local/bin/docker
RUN apt-get update && apt-get install -y --no-install-recommends procps \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/science/nextflow-seed \
    && if [ -d /root/.nextflow ]; then cp -a /root/.nextflow/. /opt/science/nextflow-seed/; fi \
    && chmod -R a+rX /opt/science/nextflow-seed
COPY nfcore.py version_policy.py run_monitor.py /opt/science/scripts/
COPY catalog.json /opt/science/references/catalog.json
COPY entrypoint.py smoke.nf /opt/science/
ENV PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 NXF_DISABLE_CHECK_LATEST=true
ENTRYPOINT ["python3", "/opt/science/entrypoint.py"]
CMD ["doctor"]
