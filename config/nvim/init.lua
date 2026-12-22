-- Neovim without plugins (0.12 or newer): what used to need a distribution is built in now.
-- The colours are retrobox, Neovim's own gruvbox.
vim.g.mapleader = " "
vim.g.maplocalleader = " "

local o = vim.opt
o.number = true
o.relativenumber = true
o.signcolumn = "yes"
o.cursorline = true
o.scrolloff = 6
o.splitright = true
o.splitbelow = true
o.wrap = false
o.linebreak = true
o.termguicolors = true
o.winborder = "rounded"
o.showmode = false
o.list = true
o.listchars = { tab = "» ", trail = "·", nbsp = "␣" }

o.expandtab = true
o.shiftwidth = 2
o.tabstop = 2
o.smartindent = true

o.ignorecase = true
o.smartcase = true
o.inccommand = "split" -- preview :s as you type it
o.undofile = true      -- undo survives closing the file
o.confirm = true
o.updatetime = 250
o.mouse = "a"
o.clipboard = "unnamedplus"
o.completeopt = { "menuone", "noselect", "popup", "fuzzy" }

o.background = "dark"
vim.cmd.colorscheme("retrobox")
-- Same background as kitty, so the blur shows through.
vim.api.nvim_set_hl(0, "Normal", { fg = "#ebdbb2", bg = "#282828" })
vim.api.nvim_set_hl(0, "SignColumn", { bg = "#282828" })

-- ── Keys ───────────────────────────────────────────────────────────────────
local map = vim.keymap.set
map("n", "<Esc>", "<cmd>nohlsearch<cr>")
map("n", "<leader>w", "<cmd>write<cr>", { desc = "Save" })
map("n", "<leader>q", "<cmd>quit<cr>", { desc = "Quit" })
map("n", "<leader>e", "<cmd>Explore<cr>", { desc = "File browser" })
map("n", "<leader>b", ":buffer <Tab>", { desc = "Buffers" })
for _, k in ipairs({ "h", "j", "k", "l" }) do
  map("n", "<C-" .. k .. ">", "<C-w>" .. k)
end
map("v", "J", ":m '>+1<cr>gv=gv", { desc = "Move lines down", silent = true })
map("v", "K", ":m '<-2<cr>gv=gv", { desc = "Move lines up", silent = true })
map("n", "<C-d>", "<C-d>zz")
map("n", "<C-u>", "<C-u>zz")

-- fzf ships a small Vim plugin with its Homebrew formula: space f for files, space / to search text.
local fzf = "/opt/homebrew/opt/fzf"
if vim.uv.fs_stat(fzf .. "/plugin/fzf.vim") then
  o.runtimepath:append(fzf)
  map("n", "<leader>f", "<cmd>FZF<cr>", { desc = "Find files" })
end
if vim.fn.executable("rg") == 1 then
  o.grepprg = "rg --vimgrep --smart-case --hidden --glob=!.git"
end
map("n", "<leader>/", function()
  vim.ui.input({ prompt = "Search: " }, function(q)
    if q and q ~= "" then
      vim.cmd("silent grep! " .. vim.fn.shellescape(q, true))
      vim.cmd.copen()
    end
  end)
end, { desc = "Search text" })

vim.g.netrw_banner = 0
vim.g.netrw_liststyle = 3

-- ── Small comforts ─────────────────────────────────────────────────────────
local group = vim.api.nvim_create_augroup("mine", { clear = true })
local function on(event, cb, pattern)
  vim.api.nvim_create_autocmd(event, { group = group, callback = cb, pattern = pattern })
end

on("TextYankPost", function() vim.hl.on_yank({ timeout = 150 }) end)

-- Open a file where you left it.
on("BufReadPost", function(ev)
  local line = vim.api.nvim_buf_get_mark(ev.buf, '"')[1]
  if line > 1 and line <= vim.api.nvim_buf_line_count(ev.buf) then
    vim.cmd('normal! g`"zz')
  end
end)

on("FileType", function()
  vim.opt_local.wrap = true
  vim.opt_local.spell = true
end, { "markdown", "gitcommit", "text" })

on("FileType", function()
  vim.opt_local.shiftwidth = 4
  vim.opt_local.tabstop = 4
end, { "python", "rust", "c", "cpp" })

-- Better highlighting wherever Neovim already has the parser.
on("FileType", function(ev) pcall(vim.treesitter.start, ev.buf) end)

-- ── Language servers ───────────────────────────────────────────────────────
-- Each one starts only if it is installed. Built-in keys: K docs, grn rename, gra action,
-- grr references, gri implementation; plus gd below.
local servers = {
  ruff = { cmd = { "ruff", "server" }, filetypes = { "python" }, root_markers = { "pyproject.toml", ".git" } },
  pyright = { cmd = { "pyright-langserver", "--stdio" }, filetypes = { "python" }, root_markers = { "pyproject.toml", ".git" } },
  ts_ls = {
    cmd = { "typescript-language-server", "--stdio" },
    filetypes = { "javascript", "javascriptreact", "typescript", "typescriptreact" },
    root_markers = { "tsconfig.json", "package.json", ".git" },
  },
  rust_analyzer = { cmd = { "rust-analyzer" }, filetypes = { "rust" }, root_markers = { "Cargo.toml" } },
  gopls = { cmd = { "gopls" }, filetypes = { "go" }, root_markers = { "go.mod", ".git" } },
  clangd = { cmd = { "clangd" }, filetypes = { "c", "cpp", "cuda" }, root_markers = { "compile_commands.json", ".git" } },
}
for name, cfg in pairs(servers) do
  if vim.fn.executable(cfg.cmd[1]) == 1 then
    vim.lsp.config(name, cfg)
    vim.lsp.enable(name)
  end
end

on("LspAttach", function(ev)
  local client = assert(vim.lsp.get_client_by_id(ev.data.client_id))
  map("n", "gd", vim.lsp.buf.definition, { buffer = ev.buf, desc = "Definition" })
  map("n", "<leader>=", vim.lsp.buf.format, { buffer = ev.buf, desc = "Format" })
  if client:supports_method("textDocument/completion") then
    vim.lsp.completion.enable(true, client.id, ev.buf, { autotrigger = true })
  end
end)

vim.diagnostic.config({ virtual_text = { prefix = "●" }, severity_sort = true })
