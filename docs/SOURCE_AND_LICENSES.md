# Source-publication and licensing notes

Reviewed on **5 December 2026** for publication of the accepted FinSight source. This records the scope of the check; it does not grant new rights or authorize binary, image, model or dataset distribution.

## Project source

The repository has no project `LICENSE` file or declared open-source license. None was invented or added during publication. Public source publication is authorized by the project owner; it is not described as an MIT/Apache-licensed open-source release. GitHub documents the distinction between a public repository and an explicitly licensed project in [Licensing a repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).

Implementation and tests were generated with Codex under the owner's requirements. The inspected tracked tree contains project source, configuration templates, tests, documentation and review evidence, rather than vendored dependency source, installed packages, container archives or model weights. No third-party license headers were removed.

## Dependencies and model

The following license declarations were read from the existing installed package metadata; versions were compared with `uv.lock`. These dependencies are referenced, not bundled as source or binaries in this publication.

| Direct runtime package | Version inspected | Declared license |
| --- | --- | --- |
| httpx | 0.28.1 | BSD-3-Clause |
| pydantic | 2.14.3 | MIT |
| duckdb | 1.5.6 | MIT classifier |
| pytz | 2026.6 | MIT |
| beautifulsoup4 | 4.15.0 | MIT |
| qdrant-client | 1.20.0 | Apache-2.0 |
| fastembed | 0.9.1 | Apache-2.0 |
| fastapi | 0.163.1 | MIT |
| uvicorn | 0.54.0 | BSD-3-Clause |
| streamlit | 1.67.0 | Apache-2.0 |

The upstream [BGE model card](https://huggingface.co/BAAI/bge-small-en-v1.5#license) identifies MIT licensing; weights remain excluded. The [Qdrant server license](https://github.com/qdrant/qdrant/blob/master/LICENSE) is Apache-2.0; no Qdrant binary or image is being published. The lockfile also contains transitive, optional-provider and other-platform dependencies. Optional LlamaParse/OpenAI/RAGAS packages were not installed in the inspected environment; they are not enabled, vendored or independently re-audited here. This is a source-artifact review, not a complete transitive binary-distribution license certification.

## SEC facts, excerpts and screenshots

Public SEC URLs, financial facts and selected attributed filing excerpts are retained as research/evaluation evidence. The complete downloaded filing corpus, Company Facts cache, databases and model files remain private local runtime artifacts.

The SEC's [Website Dissemination policy](https://www.sec.gov/about/privacy-information) permits copying or redistribution of information presented on its site without the SEC's permission and requests appropriate citation. It separately restricts use of its seal, logos and trademarks. This project retains original SEC citations and does not use the SEC seal or imply SEC affiliation. This is not a claim that every company-authored filing is public domain, nor a license grant over third-party material. Model/dependency licenses do not relicense Apple filing text.

The screenshots are application captures from reviewed local runs, with source citations visible. Existing review checks inspected them for private contact details and credentials. They are not stock imagery or claimed public deployment screenshots. Vulnerability reports retain upstream advisory references; their public reference URLs and package identifiers are not private contact credentials.

## Publication boundary

No material source-publication licensing blocker was identified within this inspected scope. No model weights, third-party package distributions, container images or full runtime datasets are included. A future redistribution of those artifacts, change in data source, or selection of a project license requires its own review. The absence of a licensing blocker does not waive the documented residual container vulnerabilities or authorize deployment.
