# ~/.profile - TushiOS: impostazioni di base al login.
export EDITOR=nano
export VISUAL=nano
export PAGER=less
export LESS='-R'

# Programmi installati dall'utente in ~/.local/bin
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) PATH="$HOME/.local/bin:$PATH" ;;
esac
export PATH

# Se la shell e' bash, carica anche .bashrc
if [ -n "$BASH_VERSION" ] && [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
