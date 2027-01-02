# The tiny model that the serve check and the start test load, built once from tiny-model.py.
{
  lib,
  runCommand,
  python,
  muscriptor,
}:
let
  # The script imports muscriptor from its site-packages next to the dependency environment.
  pythonWithDependencies = python.withPackages (_: muscriptor.dependencies);
in
runCommand "muscriptor-tiny-model"
  {
    strictDeps = true;
    nativeBuildInputs = [ pythonWithDependencies ];
  }
  ''
    export PYTHONPATH=${muscriptor}/${python.sitePackages}
    mkdir -p $out
    ${lib.getExe' pythonWithDependencies "python3"} ${./tiny-model.py} $out
  ''
