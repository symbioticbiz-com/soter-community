"""
Application Layer: Pipeline Run Request DTO.
Defines pure request structures for pipeline execution independent of web framework or I/O.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PipelineRunRequest:
    filename: str
    projector: str
    output_format: str
    verbosity: str
    out_lang: str
