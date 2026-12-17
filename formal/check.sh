set -euo pipefail
cd "$(dirname "$0")"
jar=${TLA_JAR:-$HOME/.cache/patient-app-starter/tla2tools.jar}
scratch=$(mktemp -d)
trap 'rm -r "$scratch"' EXIT
trap 'exit 1' HUP INT TERM
if [[ ! -f "$jar" ]]; then
  jar="$scratch/tla2tools.jar"
  curl -fsSL --retry 3 -o "$jar" https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar
fi
echo "936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88  $jar" | sha256sum -c -
check_model() {
  local module=$1 config=$2 expected=$3 result=0
  local log="$scratch/run.log"
  java -XX:+UseParallelGC -cp "$jar" tlc2.TLC -workers 1 -metadir "$scratch/states" -config "$config" "$module.tla" >"$log" 2>&1 || result=$?
  if [[ -z "$expected" ]]; then
    if [[ $result != 0 ]] || ! grep -Fq 'Model checking completed. No error has been found.' "$log"; then
      cat "$log"
      exit 1
    fi
    echo "$module passed"
    grep 'distinct states found' "$log"
  elif [[ $result == 0 ]] || ! grep -Fxq -e "Error: Invariant $expected is violated." -e "Error: Action property $expected is violated." "$log"; then
    cat "$log"
    exit 1
  else
    echo "$config reached $expected counterexample"
  fi
}
for module in AppCreator PatientIntake PatientBalance PatientEligibility; do
  fixed="${module}_fixed.cfg"
  check_model "$module" "$fixed" ""
  case "$module" in
    AppCreator) witnesses=(NoPatientSave) ;;
    PatientIntake) witnesses=(NoHandoff) ;;
    PatientBalance) witnesses=(NoReversal) ;;
    PatientEligibility) witnesses=(NoGuardianRelease NoAdultCheckout) ;;
  esac
  for witness in "${witnesses[@]}"; do
    cp "$fixed" "$scratch/witness.cfg"
    echo "INVARIANT $witness" >> "$scratch/witness.cfg"
    check_model "$module" "$scratch/witness.cfg" "$witness"
  done
done
for config in *_defect.cfg; do
  check_model "${config%%_*}" "$config" "$(awk '/^(INVARIANT|PROPERTY) / {print $2}' "$config")"
done
