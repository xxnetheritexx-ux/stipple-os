# Stipple OS: Bazzite (Fedora, KDE Plasma, Steam, Proton, the graphics drivers) plus the files in this repository.
# Bazzite's kernel and drivers stay exactly as they are. Fortnite's anti-cheat only accepts them with their original signature.

ARG BASE_IMAGE=ghcr.io/ublue-os/bazzite-nvidia-open
ARG BASE_TAG=stable

FROM scratch AS ctx
COPY build /build
COPY overrides /overrides

FROM ${BASE_IMAGE}:${BASE_TAG}
ARG IMAGE_REF=""

# 1. the few programs Bazzite does not have
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache --mount=type=cache,dst=/var/log --mount=type=tmpfs,dst=/tmp \
    /ctx/build/packages.sh

# 2. our files
COPY system_files /

# 3. names, services, boot screen
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache --mount=type=cache,dst=/var/log --mount=type=tmpfs,dst=/tmp \
    IMAGE_REF="${IMAGE_REF}" /ctx/build/configure.sh

# 4. does everything still work? If not, nothing gets published and everybody stays on the last good version
RUN --mount=type=bind,from=ctx,source=/,target=/ctx --mount=type=tmpfs,dst=/tmp --mount=type=tmpfs,dst=/run --mount=type=tmpfs,dst=/var \
    /ctx/build/check.sh
RUN bootc container lint
