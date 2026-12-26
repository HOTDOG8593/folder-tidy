#!/bin/bash
# 이 저장소의 모든 검사. 하나라도 실패하면 오류로 끝난다. 사용법: bash scripts/check.sh
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1

# 테스트 폴더 하나에 쓸 수 있는 초. Stop 훅의 제한(600초)을 넘기면 결과가 버려진다.
limit=120

# 완성 기준 테스트는 이름을 적어 둔다. 찾아서 돌리기만 하면 통째로 지워져도 통과한다.
folders=$(printf 'tests/acceptance\n'; find tests -name 'test*.py' -printf '%h\n')

while read -r folder; do
  echo "== $folder"
  timeout -k 5 "$limit" python3 -m unittest discover -s "$folder" < /dev/null
done < <(sort -u <<< "$folders")

echo "모든 검사를 통과했습니다"
