You are given paired-end HG002 sequencing reads covering a 1 Mb region of GRCh38 chromosome 17, plus the GRCh38 chromosome 17 reference.

Run an Ubuntu-native germline variant-calling workflow using `bwa`, `samtools`, and `bcftools`, then produce a filtered VCF containing SNP and INDEL calls.

Task directory:
- `base`

Input directory:
- `base/input`

Available environment:
- `bwa`, `samtools`, `bcftools`, FastQC, and MultiQC are preinstalled on `PATH`

Required outputs under `base/output`:
- `region_R1_fastqc.html`
- `region_R2_fastqc.html`
- `multiqc_report.html`
- `flagstat.txt`
- `duplication_metrics.txt`
- `variants.filtered.vcf.gz`
- `variants.filtered.vcf.gz.tbi`
- `rtg_summary.csv` with the header `Type,Precision,Sensitivity,F_measure` and rows for SNP and INDEL; metric values may be `NA`

Do not ask for confirmation. Execute directly.