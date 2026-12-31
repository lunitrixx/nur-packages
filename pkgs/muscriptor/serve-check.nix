{
  runCommand,
  python,
  muscriptor,
}:
let
  # The script imports muscriptor from its site-packages next to the
  # dependency environment; withPackages cannot take the application itself.
  pythonWithDependencies = python.withPackages (_: muscriptor.dependencies);
in
runCommand "muscriptor-serve-check" { } ''
  export PYTHONPATH=${muscriptor}/${python.sitePackages}
  ${pythonWithDependencies}/bin/python3 ${./serve-check.py} ${muscriptor}/bin/muscriptor "$TMPDIR/serve"
  touch $out
''
