# dotfiles

My terminal, on a Mac: kitty, zsh, tmux and Neovim, all in gruvbox.

![kitty with a welcome panel, Neovim, a file listing and digital rain, in gruvbox colours](assets/macos-2026.png)

## Install

```sh
git clone https://github.com/satyajitghana/my-dotfiles ~/Projects/my-dotfiles
cd ~/Projects/my-dotfiles
./install.sh --dry-run          # see what would change
./install.sh --brew --plugins   # tools, zsh plugins, then the links
```

The installer links files into your home folder. Anything already there is moved to
`~/.dotfiles-backup/<date>/`, never deleted. To take only some of it, name the parts:
`./install.sh kitty tmux`. The parts are `zsh git tmux nvim kitty fastfetch atuin btop rt`.

If you are not me, change the name and email in `home/.gitconfig` first.

## What is in it

| | |
|---|---|
| **kitty** | Tiling splits, a status bar, and a few small programs of its own (below) |
| **zsh** | oh-my-zsh and powerlevel10k, with the heavier plugins loaded after the first prompt. A new shell takes about 0.15 s |
| **tmux** | One file, no plugins, so it can be copied to any server |
| **Neovim** | One file, no plugins: built-in completion, language servers and colours. Needs 0.12 |
| **git** | delta for diffs, remembered conflict resolutions, newest branches first |
| **rt** | Every tmux pane on every machine I can ssh to, in one picker |

### kitty

| Keys | What happens |
|---|---|
| `cmd+enter` | Split the longer side, like bspwm did. If the pane is on a server, the new one opens there too |
| `cmd+shift+enter` | The same split, always on the Mac |
| `cmd+opt+arrows` | Move between panes; add `shift` to move the pane itself |
| `ctrl+cmd+arrows` | Resize |
| `cmd+opt+enter` | Zoom a pane, and back |
| `cmd+shift+up` / `down` | Jump between prompts |
| `cmd+shift+f` | The whole scrollback in Neovim |
| `cmd+shift+u` / `p` / `h` / `o` | Pick a URL, path, git hash or `file:line` off the screen |
| `cmd+shift+r` | Open `rt` |
| `ctrl+v` | Paste an image into Claude Code, even when it runs on a server |
| `cmd+shift+m` | Digital rain |

The right side of the tab bar shows what is playing, Claude Code usage, CPU and memory, the
battery and the clock. When the focused pane is on a server, the CPU and memory are that
server's, with its GPU. Each segment is a command in
[`status.toml`](config/kitty/status.toml), so adding one means writing a script that prints a line.

The Claude segment reads your Claude Code login from the Keychain to ask Anthropic for the same
percentages `/usage` shows. That address is undocumented and may stop working; the segment then
estimates from local logs. Remove its block from `status.toml` if you would rather not have it.

### rt

```
rt                       pick a tmux pane on any machine, with a live preview
rt claude                only the ones running Claude Code: working, waiting, needs approval
rt watch                 a notification when one of them is waiting for you
rt new <machine>         start Claude Code in a new session there
```

List your machines in `~/.config/rt/hosts`; there is an [example](config/rt/hosts.example).

### Settings for one machine

`~/.zshrc.local`, `~/.gitconfig.local` and `~/.tmux.conf.mine` are read last and are not in this
repository.

## Before the Mac

![Ubuntu with bspwm, polybar, neofetch, Neovim, cava and ranger, May 2021](assets/linux-2021.png)

Ubuntu 21.04 on a ROG Strix, May 2021: bspwm, polybar, rofi, picom and cava. The files are in
[`archive/linux-2021`](archive/linux-2021), and the [`linux-2021`](../../tree/linux-2021) tag is the
repository exactly as it was, installer included.
