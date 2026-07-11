
echo "===== OS ====="
uname -a
cat /etc/os-release 2>/dev/null | head -5

echo ""
echo "===== PATH (tex related) ====="
echo "$PATH" | tr ':' '\n' | grep -Ei 'tex|live|miktex' || echo "(no tex-related path segment found)"

echo ""
echo "===== which ====="
for cmd in pdflatex latex bibtex kpsewhich tlmgr xelatex lualatex; do
  printf "%-12s -> " "$cmd"
  which "$cmd" 2>/dev/null || echo "NOT FOUND"
done

echo ""
echo "===== versions ====="
for cmd in pdflatex latex bibtex kpsewhich tlmgr; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "--- $cmd ---"
    "$cmd" --version 2>&1 | head -3
    echo ""
  fi
done

echo ""
echo "===== TeX Live details ====="
if command -v kpsewhich >/dev/null 2>&1; then
  echo "TEXMFDIST: $(kpsewhich -var-value TEXMFDIST)"
  echo "TEXMFLOCAL: $(kpsewhich -var-value TEXMFLOCAL)"
  echo "SELFAUTODIR: $(kpsewhich -var-value SELFAUTODIR)"
else
  echo "kpsewhich not found"
fi

echo ""
echo "===== tlmgr platform (if available) ====="
if command -v tlmgr >/dev/null 2>&1; then
  tlmgr platform 2>&1 | head -10
  echo ""
  tlmgr info scheme-full scheme-medium scheme-basic 2>&1 | grep -E '^scheme-' || true
else
  echo "tlmgr not found"
fi

echo ""
echo "===== required packages check ====="
for pkg in zref-savepos zref-user lineno empheq adjustbox changepage framed layouts caption etoolbox; do
  path=$(kpsewhich "${pkg}.sty" 2>/dev/null)
  if [ -n "$path" ]; then
    echo "OK  $pkg -> $path"
  else
    echo "MISSING  $pkg"
  fi
done

echo ""
echo "===== quick compile test ====="
pdflatex -interaction=nonstopmode -version >/dev/null 2>&1 && echo "pdflatex runnable: YES" || echo "pdflatex runnable: NO"