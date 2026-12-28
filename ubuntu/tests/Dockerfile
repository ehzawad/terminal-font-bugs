# test machine: an Ubuntu with its terminals (24.04 has no Ptyxis yet), editors and a desktop without a screen
ARG REL=26.04
FROM ubuntu:$REL
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends $(apt-cache pkgnames | grep -x ptyxis) gnome-terminal vim neovim zsh bash tmux screen less nano git bsdextrautils \
    sway grim wtype xvfb xauth x11-utils xdotool imagemagick dbus dbus-x11 mesa-vulkan-drivers libgl1-mesa-dri adwaita-icon-theme gsettings-desktop-schemas \
    python3 python3-gi python3-gi-cairo python3-pil gir1.2-vte-2.91 gir1.2-vte-3.91 libharfbuzz-bin fonts-noto-core fonts-noto-mono fonts-ubuntu fonts-dejavu-core \
    ca-certificates procps file ncurses-term sudo > /dev/null
# with both editors installed the command vim starts Neovim
RUN update-alternatives --set vim /usr/bin/vim.basic && update-alternatives --set vi /usr/bin/vim.basic && useradd -m -s /bin/bash u
