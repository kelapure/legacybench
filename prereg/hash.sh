#!/usr/bin/env bash
# Freeze or verify the pre-registration (docs/00 section 12, F9).
#   bash prereg/hash.sh                -> refuses a dirty tree, writes prereg/HASHES.txt (file hashes and
#                                         the sandbox image id), commits it and creates tag prereg-pilot-v0
#   bash prereg/hash.sh --check        -> verifies the registered files are unchanged
#   bash prereg/hash.sh --check-image  -> also verifies the local sandbox image is the registered one
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
IMAGE_TAG="${IMAGE_TAG:-legacybench/java-migration:pilot-v0}"
FILES=(
  prereg/PREREG.md prereg/runplan.yaml tasks/pilot.yaml legacybench/prices.yaml requirements.lock
  legacybench/tasks.py legacybench/ledger.py
  legacybench/solvers/single_shot.py legacybench/solvers/agentic.py
  legacybench/scorers/gates.py legacybench/scorers/evidence.py legacybench/scorers/grading.py
  legacybench/scorers/java_migration.py legacybench/probe/ceiling.py
  legacybench/analysis/report.py legacybench/analysis/estimators.py legacybench/analysis/power.py
  docker/java-migration.Dockerfile docker/compose.yaml scripts/build_image.sh
)

case "${1:-}" in
  --check|--check-image)
    if [[ ! -f prereg/HASHES.txt ]]; then
      echo "not frozen yet (no prereg/HASHES.txt); runs before freezing are pilots of the pilot" >&2
      exit 0
    fi
    grep -E '^[0-9a-f]{64}  ' prereg/HASHES.txt | sha256sum -c -
    if [[ "$1" == "--check-image" ]]; then
      want="$(awk '$1 == "image" {print $3}' prereg/HASHES.txt)"
      have="$(docker image inspect --format '{{.Id}}' "$IMAGE_TAG")"
      if [[ "$want" != "$have" ]]; then
        echo "sandbox image $IMAGE_TAG is $have; the registration holds $want" >&2
        exit 1
      fi
      echo "image $IMAGE_TAG: OK"
    fi
    exit 0
    ;;
  "") ;;
  *) echo "usage: bash prereg/hash.sh [--check | --check-image]" >&2; exit 2 ;;
esac

if [[ -n "$(git status --porcelain)" ]]; then
  echo "refusing to freeze: the working tree has changes; commit them first so the tag holds what the hashes describe" >&2
  git status --short >&2
  exit 1
fi
for f in "${FILES[@]}"; do
  git ls-files --error-unmatch "$f" >/dev/null 2>&1 || { echo "refusing to freeze: $f is not committed" >&2; exit 1; }
done
if ! image_id="$(docker image inspect --format '{{.Id}}' "$IMAGE_TAG" 2>/dev/null)"; then
  echo "refusing to freeze: build the sandbox image $IMAGE_TAG first; its id is part of the registration" >&2
  exit 1
fi

sha256sum "${FILES[@]}" > prereg/HASHES.txt
echo "image $IMAGE_TAG $image_id" >> prereg/HASHES.txt
echo "frozen $(date -u +%FT%TZ)" >> prereg/HASHES.txt
cat prereg/HASHES.txt
if git rev-parse -q --verify refs/tags/prereg-pilot-v0 >/dev/null; then
  echo "tag prereg-pilot-v0 already exists; not moving it" >&2
else
  git add prereg/HASHES.txt && git commit -q -m "Freeze pilot pre-registration" && git tag -a prereg-pilot-v0 -m "Pre-registration freeze"
  echo "tagged prereg-pilot-v0; push with: git push origin prereg-pilot-v0"
fi
