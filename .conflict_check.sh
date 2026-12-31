#!/bin/zsh
setopt sh_wordsplit
BRANCH=$1
BASE=main
cd "/Users/shu/WorkBuddy AI/2026-12-17-09-59-06/ai-pojia"
prs=$(gh pr list --repo zgx949/ai-pojia --state open --limit 100 --json number | python3 -c "import sys,json;print(' '.join(str(i['number']) for i in json.load(sys.stdin)))")
new_conflicts=0
total=0
for n in $prs; do
  if ! git rev-parse --verify "refs/pull/$n/head" >/dev/null 2>&1; then
    git fetch -q origin "refs/pull/$n/head:refs/pull/$n/head" 2>/dev/null || continue
  fi
  git merge-tree --write-tree $BASE "refs/pull/$n/head" >/dev/null 2>&1
  base_rc=$?
  git merge-tree --write-tree $BRANCH "refs/pull/$n/head" >/dev/null 2>&1
  branch_rc=$?
  total=$((total+1))
  if [ "$base_rc" -eq 0 ] && [ "$branch_rc" -ne 0 ]; then
    echo "NEW CONFLICT PR #$n"
    new_conflicts=$((new_conflicts+1))
  fi
done
echo "Checked $total open PRs; new conflicts: $new_conflicts"
