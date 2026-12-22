#!/usr/bin/env bash
# Link these dotfiles into $HOME.
#
#   ./install.sh                 link everything; whatever is in the way is moved to a backup folder
#   ./install.sh --dry-run       only say what would happen
#   ./install.sh nvim tmux       link only these
#   ./install.sh --brew          also install the Brewfile
#   ./install.sh --plugins       also fetch oh-my-zsh, the prompt and the zsh plugins, or update them
#
# Nothing is deleted. Running it twice changes nothing.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP="$HOME/.dotfiles-backup/$(date +%Y-%m-%d-%H%M%S)"
DRY=0 BREW=0 PLUGINS=0
ONLY=()

# name | file in this repo | where it goes
LINKS="
zsh|home/.zshrc|.zshrc
zsh|home/.zprofile|.zprofile
zsh|home/.p10k.zsh|.p10k.zsh
git|home/.gitconfig|.gitconfig
git|config/git/ignore|.config/git/ignore
tmux|home/.tmux.conf|.tmux.conf
nvim|config/nvim|.config/nvim
kitty|config/kitty/kitty.conf|.config/kitty/kitty.conf
kitty|config/kitty/gruvbox-dark.conf|.config/kitty/gruvbox-dark.conf
kitty|config/kitty/quick-access-terminal.conf|.config/kitty/quick-access-terminal.conf
kitty|config/kitty/logo.png|.config/kitty/logo.png
kitty|config/kitty/tab_bar.py|.config/kitty/tab_bar.py
kitty|config/kitty/split_here.py|.config/kitty/split_here.py
kitty|config/kitty/paste_image.py|.config/kitty/paste_image.py
kitty|config/kitty/status.toml|.config/kitty/status.toml
kitty|config/kitty/status|.config/kitty/status
kitty|config/kitty/fx|.config/kitty/fx
fastfetch|config/fastfetch/config.jsonc|.config/fastfetch/config.jsonc
atuin|config/atuin/config.toml|.config/atuin/config.toml
btop|config/btop/btop.conf|.config/btop/btop.conf
rt|bin/rt|.local/bin/rt
"

usage() { sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; }

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=1 ;;
    --brew) BREW=1 ;;
    --plugins) PLUGINS=1 ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "unknown option: $arg" >&2; usage >&2; exit 2 ;;
    *) grep -q "^$arg|" <<<"$LINKS" || { echo "nothing called '$arg' here" >&2; exit 2; }
       ONLY+=("$arg") ;;
  esac
done

wanted() {
  [ ${#ONLY[@]} -eq 0 ] && return 0
  local o; for o in "${ONLY[@]}"; do [ "$o" = "$1" ] && return 0; done
  return 1
}

run() { if [ "$DRY" = 1 ]; then echo "  would run: $*"; else "$@"; fi; }

link() {
  local src="$REPO/$1" dst="$HOME/$2"
  if [ "$(readlink "$dst" 2>/dev/null || true)" = "$src" ]; then
    echo "  ok      ~/$2"; return
  fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    echo "  backup  ~/$2 -> ${BACKUP/#$HOME/~}/$2"
    if [ "$DRY" = 0 ]; then mkdir -p "$(dirname "$BACKUP/$2")"; mv "$dst" "$BACKUP/$2"; fi
  fi
  echo "  link    ~/$2"
  if [ "$DRY" = 0 ]; then mkdir -p "$(dirname "$dst")"; ln -s "$src" "$dst"; fi
}

fetch() {  # url, folder
  if [ -d "$2/.git" ]; then
    echo "  update  ${2/#$HOME/~}"
    run git -C "$2" pull --quiet --ff-only || echo "  skipped ${2/#$HOME/~}: it has local changes"
  else
    echo "  fetch   ${2/#$HOME/~}"
    run git clone --quiet --depth 1 "$1" "$2"
  fi
}

if [ "$BREW" = 1 ]; then
  command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh" >&2; exit 1; }
  echo "Homebrew"; run brew bundle --file "$REPO/Brewfile"
fi

if [ "$PLUGINS" = 1 ]; then
  echo "zsh plugins"
  Z="$HOME/.oh-my-zsh"; P="$Z/custom/plugins"; G=https://github.com
  fetch $G/ohmyzsh/ohmyzsh "$Z"
  fetch $G/romkatv/powerlevel10k "$Z/custom/themes/powerlevel10k"
  fetch $G/romkatv/zsh-defer "$P/zsh-defer"
  fetch $G/Aloxaf/fzf-tab "$P/fzf-tab"
  fetch $G/hlissner/zsh-autopair "$P/autopair"
  fetch $G/zsh-users/zsh-autosuggestions "$P/zsh-autosuggestions"
  fetch $G/zdharma-continuum/fast-syntax-highlighting "$P/fast-syntax-highlighting"
  fetch $G/zsh-users/zsh-history-substring-search "$P/zsh-history-substring-search"
fi

echo "Links"
while IFS='|' read -r name src dst; do
  [ -n "$name" ] && wanted "$name" && link "$src" "$dst"
done <<<"$LINKS" || true

[ "$DRY" = 1 ] && echo "Dry run: nothing was changed."
[ -d "$BACKUP" ] && echo "Your old files are in ${BACKUP/#$HOME/~}"
exit 0
