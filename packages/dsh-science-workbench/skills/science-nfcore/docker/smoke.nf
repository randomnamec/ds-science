nextflow.enable.dsl = 2

process VERIFY_MOUNT {
    containerOptions '--entrypoint ""'
    cpus 1
    memory '256 MB'
    publishDir params.outdir, mode: 'copy'
    input:
    path input_file
    output:
    path 'verified.json'
    script:
    """
    python3 - <<'PY'
    import hashlib,json
    data=open('${input_file}', 'rb').read()
    json.dump({'sha256':hashlib.sha256(data).hexdigest(),'lines':len(data.splitlines())},open('verified.json','w'),sort_keys=True)
    PY
    """
}

workflow {
    VERIFY_MOUNT(Channel.fromPath(params.input, checkIfExists: true))
}
