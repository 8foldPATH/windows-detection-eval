"""Convert a Sigma rule to KQL with the sentinel_asim pipeline and run it on the emulator."""

import sys
from pathlib import Path

from sigma.backends.kusto import KustoBackend
from sigma.collection import SigmaCollection
from sigma.pipelines.sentinelasim import sentinel_asim_pipeline
from sigma.processing.pipeline import ProcessingItem, ProcessingPipeline
from sigma.processing.transformations import FieldMappingTransformation

from load import kusto

# pySigma-backend-kusto 1.0.1 maps OriginalFileName to TargetProcessFileOriginalName and
# TargetProcessFilename, then rejects TargetProcessFilename because its own list of
# imProcessCreate columns leaves it out. For Sysmon data, TargetProcessFilename is the column
# that holds the original file name; TargetProcessFileOriginalName is empty.
# Step 1 (before sentinel_asim): map OriginalFileName to the column the check accepts.
# Step 2 (after sentinel_asim): widen it to search both columns.
# Pipelines joined with + run in the order written.
BEFORE_ASIM = ProcessingPipeline(
    name="OriginalFileName to an accepted column",
    items=[
        ProcessingItem(
            identifier="originalfilename_before_asim",
            transformation=FieldMappingTransformation(
                {"OriginalFileName": "TargetProcessFileOriginalName"}
            ),
        )
    ],
)
AFTER_ASIM = ProcessingPipeline(
    name="Search both original file name columns",
    items=[
        ProcessingItem(
            identifier="originalfilename_after_asim",
            transformation=FieldMappingTransformation(
                {"TargetProcessFileOriginalName": ["TargetProcessFileOriginalName", "TargetProcessFilename"]}
            ),
        )
    ],
)


def to_kql(rule_path):
    rules = SigmaCollection.from_yaml(Path(rule_path).read_text(encoding="utf-8"))
    backend = KustoBackend(processing_pipeline=BEFORE_ASIM + sentinel_asim_pipeline() + AFTER_ASIM)
    queries = backend.convert(rules)
    if len(queries) != 1:
        raise ValueError(f"Expected one query from {rule_path}, got {len(queries)}")
    return queries[0]


def run(rule_path):
    return kusto(to_kql(rule_path))


if __name__ == "__main__":
    query = to_kql(sys.argv[1])
    print(query, end="\n\n")
    hits = kusto(query)
    print(f"{len(hits)} hits")
    for hit in hits:
        print(hit.get("TimeGenerated"), hit.get("TargetProcessCommandLine", "")[:100])