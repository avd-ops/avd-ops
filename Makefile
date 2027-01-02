# Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft.
SHELL := /bin/sh

SUB ?= <target-subscription>
LOC ?= centralus
PLANES ?= azure
PRIVATE_REPO ?= <owner>/avd-private
PREFIX ?= avdlz
ENV ?= dev
PARAM ?= parameters/dev.bicepparam
HOSTS ?= 1
VM_SIZE ?= Standard_E4as_v5
# Pinned component/repo refs synced from platform-release.json (avd-toolkit deploy/, avd-inspect, avd-toolkit standards/):
LZ_REF ?= main
CS_REF ?= v1.9.0
ASSESS_REF ?= main

.PHONY: replicate
replicate:
	pwsh -NoLogo -NoProfile -File scripts/ops/Invoke-AvdReplication.ps1 \
		-SubscriptionName "$(SUB)" \
		-Location "$(LOC)" \
		-Planes $(PLANES) \
		-PrivateRepo "$(PRIVATE_REPO)" \
		-NamePrefix "$(PREFIX)" \
		-Environment "$(ENV)" \
		-ParameterFile "$(PARAM)" \
		-SessionHostCount $(HOSTS) \
		-SessionHostVmSize "$(VM_SIZE)" \
		-LandingZoneRef "$(LZ_REF)" \
		-CurrentStateRef "$(CS_REF)" \
		-AssessRef "$(ASSESS_REF)"
