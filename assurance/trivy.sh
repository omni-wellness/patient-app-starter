set -euo pipefail
cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
trap 'rm -r "$scratch"' EXIT
trap 'exit 1' HUP INT TERM
case "$(uname -sm)" in
  Linux\ x86_64)
    platform=Linux-64bit
    digest=c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6 ;;
  Darwin\ arm64)
    platform=macOS-ARM64
    digest=83a0ed9b360e31c07b9bdfed3dadea01136f83fbe3b7f6f57112b2aa033783c5 ;;
  *) exit 2 ;;
esac
curl -fLsS --retry 3 -o "$scratch/trivy.tgz" "https://github.com/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_${platform}.tar.gz"
echo "$digest  $scratch/trivy.tgz" | sha256sum -c -
tar -xzf "$scratch/trivy.tgz" -C "$scratch" trivy
export TRIVY_DISABLE_TELEMETRY=true
"$scratch/trivy" fs --exit-code 1 --severity HIGH,CRITICAL --ignorefile "" --ignore-unfixed=false --include-dev-deps --scanners vuln,secret,misconfig,license --no-progress .
