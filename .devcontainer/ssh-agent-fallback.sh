# ssh-agent fallback (post-create.sh)
# shellcheck shell=sh

# VS Code sets SSH_AUTH_SOCK only in its own terminals; elsewhere (docker exec, Warp) use its newest agent socket.
if [ ! -S "${SSH_AUTH_SOCK:-}" ]; then
  vscode_sock=$(find /tmp -maxdepth 1 -name 'vscode-ssh-auth-*.sock' -type s -user "$(id -u)" -exec ls -t {} + 2>/dev/null | head -n 1)
  [ -n "$vscode_sock" ] && export SSH_AUTH_SOCK="$vscode_sock"
  unset vscode_sock
fi
