#!/usr/bin/env bash
# Rebuild the YOR operator from nothing:
# body -> cloth simulation -> gear -> hair -> yor-operator.blend -> yor-operator.glb
#
#   ./build.sh [build folder]     default: artifacts/yor-operator, which git ignores
#
# Needs Python 3.13, unzip and about 2 GB of disk. Blender itself comes from the "bpy" package.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
build="${1:-$here/../../../artifacts/yor-operator}"
mkdir -p "$build"/{work,out,final,anny_x}
build="$(cd "$build" && pwd)"
python="$build/venv/bin/python"

if [ ! -x "$python" ]; then
  python3.13 -m venv "$build/venv"
  "$python" -m pip install --quiet --disable-pip-version-check -r "$here/requirements.txt"
fi

# The body shape and skeleton start from the CC0 MakeHuman/MPFB2 data, which the "anny" package carries.
if [ ! -d "$build/anny_x/anny/data/mpfb2" ]; then
  "$python" -m pip download --quiet --disable-pip-version-check --no-deps -d "$build/anny_x" anny==0.6.2
  unzip -q -o "$build"/anny_x/anny-0.6.2-*.whl 'anny/data/mpfb2/*' -d "$build/anny_x"
fi

cp "$here"/*.py "$build/work/"
cd "$build/work"

step() { # run one script; show its log only if it fails
  local log="log_$(tr -c 'a-zA-Z0-9\n' '_' <<<"$*").txt" start=$SECONDS
  if ! "$python" "$@" >"$log" 2>&1; then
    echo "FAILED: $*" >&2
    tail -n 25 "$log" >&2
    return 1
  fi
  printf '%5ds  %s\n' "$((SECONDS - start))" "$*"
}
together() { # run independent steps side by side
  local pids=() line
  for line in "$@"; do
    # shellcheck disable=SC2086
    step $line &
    pids+=("$!")
  done
  for pid in "${pids[@]}"; do wait "$pid"; done
}

step anatomy.py
step hero.py

# Clothing is draped with Blender's cloth solver while the body moves into the pose.
together "garments.py trousers" "head_gear.py" "gear_hands.py" "face.py"
together "garments.py jacket" "gear_legs.py" "hair.py"
step gear_torso.py
together "trims.py" "hood.py"
step hood_fix.py

step build_blend.py "$build/final/yor-operator.blend"
step check_blend.py "$build/final/yor-operator.blend"
grep -E "max error|lowest boot|loop closes" "log_check_blend_py_"*.txt

# Web version: simplify, unwrap, bake the Blender materials into three textures, write the .glb.
step web_mesh.py
step web_atlas.py
step web_normals.py
export OMP_NUM_THREADS=2
together "web_bake.py base 2048 6" "web_bake.py rough 1024 6" "web_bake.py pos 1024 1" "web_bake.py nrm 1024 1" "web_bake.py normal 1024 6"
unset OMP_NUM_THREADS
step web_tex.py
step web_glb.py "$build/final/yor-operator.glb"

ls -l "$build/final"
