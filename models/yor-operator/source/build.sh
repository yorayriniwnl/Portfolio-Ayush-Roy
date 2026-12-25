#!/usr/bin/env bash
# Rebuild the YOR operator from nothing: body -> cloth simulation -> gear -> hair -> .glb
#
#   ./build.sh [build folder]         the standing figure: yor-operator.blend and yor-operator.glb
#   ./build.sh --lab [build folder]   the seated figure in the site's Lab scene: yor-operator-seated.glb
#
# The build folder is artifacts/yor-operator unless you name another; git ignores that one.
# Needs Python 3.13, unzip and about 2 GB of disk. Blender itself comes from the "bpy" package.
set -euo pipefail

lab=
if [ "${1:-}" = "--lab" ]; then
  lab=1
  shift
fi
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
build="${1:-$here/../../../artifacts/yor-operator}"
mkdir -p "$build"/{final,anny_x}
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

# Every step reads the pose from its work folder, so each figure has a folder of its own.
base="$build"
if [ -n "$lab" ]; then
  base="$build/lab"
  mkdir -p "$base"
  ln -sfn "$build/anny_x" "$base/anny_x"
fi
mkdir -p "$base"/{work,out}
cp "$here"/*.py "$base/work/"
cd "$base/work"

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
if [ -n "$lab" ]; then step seated.py; else step hero.py; fi

# Clothing is draped with Blender's cloth solver while the body moves into the pose.
together "garments.py trousers" "head_gear.py" "gear_hands.py" "face.py"
together "garments.py jacket" "gear_legs.py" "hair.py"
step gear_torso.py
together "trims.py" "hood.py"
step hood_fix.py

if [ -n "$lab" ]; then
  step rifle.py
else
  step build_blend.py "$build/final/yor-operator.blend"
  step check_blend.py "$build/final/yor-operator.blend"
  grep -E "max error|lowest boot|loop closes" "log_check_blend_py_"*.txt
fi

# Web version: simplify, unwrap, bake the Blender materials into three textures, write the .glb.
# The Lab's camera comes close, and it never sees the figure's back: finer steps, spent only where they show.
if [ -n "$lab" ]; then step web_mesh.py 0.75; else step web_mesh.py; fi
step web_atlas.py
step web_normals.py
export OMP_NUM_THREADS=2
together "web_bake.py base 2048 6" "web_bake.py rough 1024 6" "web_bake.py pos 1024 1" "web_bake.py nrm 1024 1" "web_bake.py normal 1024 6"
unset OMP_NUM_THREADS
step web_tex.py
if [ -n "$lab" ]; then
  step lab_glb.py "$build/final/yor-operator-seated.glb"
else
  step web_glb.py "$build/final/yor-operator.glb"
fi

ls -l "$build/final"
