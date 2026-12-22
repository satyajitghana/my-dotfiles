# zsh: oh-my-zsh for the basics, powerlevel10k for the prompt, everything else after the first
# prompt so a new shell is usable at once. Machine-only settings go in ~/.zshrc.local.

# Welcome panel in new kitty windows and tabs (not in splits, ssh, tmux or `exec zsh`).
# It prints, so it must sit above the instant prompt. Splits set KITTY_NO_WELCOME.
if [[ -o login && -n $KITTY_WINDOW_ID && -z $KITTY_NO_WELCOME && -z $SSH_CONNECTION && -z $TMUX ]] && (( $+commands[fastfetch] )); then
  fastfetch
fi

# Powerlevel10k instant prompt. Anything that prints or asks for input goes above this.
if [[ -r "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh" ]]; then
  source "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh"
fi

# ── oh-my-zsh ───────────────────────────────────────────────────────────────
export ZSH="$HOME/.oh-my-zsh"
ZSH_THEME="powerlevel10k/powerlevel10k"
plugins=(git pip command-not-found direnv sudo extract copypath copyfile colored-man-pages)

ZSH_DISABLE_COMPFIX=true                 # skip the permissions audit on every start
zstyle ':omz:update' mode reminder       # never block a new shell on an update check
ZSH_AUTOSUGGEST_USE_ASYNC=1
ZSH_AUTOSUGGEST_MANUAL_REBIND=1
ZSH_AUTOSUGGEST_BUFFER_MAX_SIZE=40
# The magic paste replays pasted text one character at a time, very slow for long text.
DISABLE_MAGIC_FUNCTIONS="true"
# Keep the other half of it: quoting ? and & while typing a URL. (kitty quotes pasted URLs itself.)
autoload -Uz url-quote-magic && zle -N self-insert url-quote-magic
source $ZSH/oh-my-zsh.sh
[[ -f ~/.p10k.zsh ]] && source ~/.p10k.zsh

# ── Environment ─────────────────────────────────────────────────────────────
(( $+commands[nvim] )) && export EDITOR=nvim VISUAL=nvim
export BAT_THEME=gruvbox-dark

[[ -f ~/.cargo/env ]] && source ~/.cargo/env
[[ -f ~/.local/bin/env ]] && source ~/.local/bin/env
export PNPM_HOME="$HOME/Library/pnpm"
path=("$PNPM_HOME/bin" "$PNPM_HOME" "$HOME/.local/bin" $path)
typeset -U path PATH                     # kitty passes its own PATH down; drop the repeats

# ── History, folders, completion ────────────────────────────────────────────
HISTSIZE=100000
SAVEHIST=100000
setopt SHARE_HISTORY HIST_IGNORE_ALL_DUPS HIST_IGNORE_SPACE HIST_REDUCE_BLANKS EXTENDED_HISTORY
setopt AUTO_CD AUTO_PUSHD PUSHD_IGNORE_DUPS PUSHD_SILENT INTERACTIVE_COMMENTS
HISTORY_SUBSTRING_SEARCH_HIGHLIGHT_FOUND='bg=#504945,fg=#fabd2f,bold'
HISTORY_SUBSTRING_SEARCH_ENSURE_UNIQUE=1

zstyle ':completion:*' matcher-list 'm:{a-z}={A-Za-z}'
zstyle ':fzf-tab:*' switch-group '<' '>'
zstyle ':fzf-tab:complete:cd:*' fzf-preview 'eza -1 --color=always $realpath'
zstyle ':fzf-tab:complete:*:*' fzf-flags --color=bg+:#3c3836,hl:#fabd2f,hl+:#fabd2f,pointer:#fe8019

# `d` lists the folders you have been in; `1` to `9` jump back.
alias d='dirs -v | head -10'
for i in {1..9}; do alias "$i"="cd +$i"; done; unset i
mkcd() { mkdir -p -- "$1" && cd -- "$1" }

# After every cd, the first 20 entries, so you see where you landed.
autoload -Uz add-zsh-hook add-zle-hook-widget
_ls_on_cd() { eza --icons=auto --group-directories-first --oneline --color=always 2>/dev/null | head -20 | column -c "${COLUMNS:-120}" }
add-zsh-hook chpwd _ls_on_cd

# ── Aliases ─────────────────────────────────────────────────────────────────
alias ls='eza --icons=auto --group-directories-first'
alias ll='eza -lh --icons=auto --git --group-directories-first'
alias la='eza -lah --icons=auto --git --group-directories-first'
alias lt='eza --tree --level=2 --icons=auto --git-ignore'
alias b='bat'
alias lg='lazygit'
alias top='btop'
alias du='dust'                          # `command du` for the original
alias df='duf'
alias help='tldr'                        # `help tar`: examples instead of the man page
alias vi='vim'
alias grep='grep --color=auto'
alias please='sudo'
alias pls='please'
alias scheck='shellcheck'
alias cdp='cd ~/Projects'
alias wttr='curl wttr.in'
alias gll='git log --graph --pretty=oneline --abbrev-commit'
alias git_unmerged='git --no-pager diff --name-only --diff-filter=U'
alias F="echo '\033[0;31mpaid respect\033[0m'"

# ── kitty ───────────────────────────────────────────────────────────────────
# After every command, switch off the terminal modes a dead remote program can leave on (mouse
# tracking, focus reports). Without this, a dropped ssh session running vim or tmux makes the
# trackpad type escape codes at the prompt until you run `reset`.
_reset_stuck_modes() { printf '\e[?1000l\e[?1002l\e[?1003l\e[?1006l\e[?1015l\e[?1004l' }
add-zsh-hook precmd _reset_stuck_modes
add-zle-hook-widget line-init _reset_stuck_modes

# ssh from a kitty window goes through `kitten ssh`, which brings kitty's terminfo and shell
# integration along (colours, keys, images, clipboard). Anywhere else it is plain ssh with a TERM
# old servers know. `command ssh` skips this.
ssh() {
  if [[ -t 0 && -t 1 && $TERM == xterm-kitty && -n $KITTY_WINDOW_ID ]] && (( $+commands[kitten] )); then
    kitten ssh "$@"
  else
    TERM=xterm command ssh "$@"
  fi
  local rc=$?; _reset_stuck_modes; return $rc
}
kssh() { kitten ssh "$@"; local rc=$?; _reset_stuck_modes; return $rc }
icat() { kitten icat "$@" }

# `cat photo.png` shows the picture when every argument is an image and the output is the screen.
# Text, pipes and flags get the real cat. `command cat` skips this.
cat() {
  if [[ $# -gt 0 && -t 1 && $TERM == xterm-kitty && -n $KITTY_WINDOW_ID ]] && (( $+commands[kitten] )); then
    local f all_images=1
    for f in "$@"; do
      [[ -f $f && ${f:l} == *.(png|jpg|jpeg|gif|webp|bmp|tif|tiff|svg|avif|heic) ]] || { all_images=0; break }
    done
    if (( all_images )); then kitten icat "$@"; return; fi
  fi
  command cat "$@"
}
compdef _files cat
compdef _ssh kssh
compdef '_files -g "*.(#i)(png|jpg|jpeg|gif|webp|bmp|tif|tiff|svg|avif|heic)(-.)"' icat

# ── fzf, in gruvbox ─────────────────────────────────────────────────────────
# ctrl-t picks files with a preview, alt-c jumps to a folder, ctrl-r is atuin.
export FZF_DEFAULT_COMMAND='fd --type f --hidden --follow --exclude .git'
export FZF_CTRL_T_COMMAND="$FZF_DEFAULT_COMMAND"
export FZF_ALT_C_COMMAND='fd --type d --hidden --follow --exclude .git'
export FZF_DEFAULT_OPTS="--height=60% --layout=reverse --border=rounded --info=inline \
  --color=bg+:#3c3836,bg:-1,spinner:#fb4934,hl:#fabd2f,fg:#ebdbb2,header:#928374,info:#83a598,pointer:#fe8019 \
  --color=marker:#fe8019,fg+:#ebdbb2,prompt:#b8bb26,hl+:#fabd2f,border:#665c54"
export FZF_CTRL_T_OPTS="--preview 'bat --color=always --style=numbers --line-range=:200 {}'"
export FZF_ALT_C_OPTS="--preview 'eza --tree --level=2 --icons=always --color=always {} | head -60'"

# ── Deferred: loaded right after the first prompt is drawn ──────────────────
# Order matters: fzf before atuin (atuin owns ctrl-r), fzf-tab before the plugins that wrap
# widgets, syntax highlighting near the end.
_zc=${XDG_CACHE_HOME:-$HOME/.cache}/zsh; mkdir -p $_zc
# Write a tool's init script once, and again only when the tool itself changes.
_cached_init() {  # name, command...
  (( $+commands[$2] )) || return 0
  local f=$_zc/$1-init.zsh bin=${commands[$2]:A}; shift
  [[ -s $f && $f -nt $bin ]] || "$@" >| $f
  source $f
}
_zp=$ZSH/custom/plugins
if [[ -f $_zp/zsh-defer/zsh-defer.plugin.zsh ]]; then
  source $_zp/zsh-defer/zsh-defer.plugin.zsh
  zsh-defer _cached_init fzf    fzf --zsh
  zsh-defer _cached_init zoxide zoxide init zsh
  zsh-defer _cached_init atuin  atuin init zsh --disable-up-arrow
  zsh-defer source $_zp/fzf-tab/fzf-tab.plugin.zsh
  zsh-defer source $_zp/autopair/autopair.plugin.zsh
  zsh-defer source $_zp/zsh-autosuggestions/zsh-autosuggestions.zsh
  zsh-defer source $_zp/fast-syntax-highlighting/fast-syntax-highlighting.plugin.zsh
  zsh-defer source $_zp/zsh-history-substring-search/zsh-history-substring-search.zsh
  # Type the start of a command, then up and down only step through history that matches.
  zsh-defer -c 'bindkey "^[[A" history-substring-search-up; bindkey "^[OA" history-substring-search-up; bindkey "^[[B" history-substring-search-down; bindkey "^[OB" history-substring-search-down'
fi

[[ -f ~/.zshrc.local ]] && source ~/.zshrc.local
true   # so a missing local file does not start the shell with a red prompt
