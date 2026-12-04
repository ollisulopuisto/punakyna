/* Punakynä.app/Contents/MacOS/punakyna: runs the bundled Python with the
 * bundled libvoikko and Finnish dictionary, so nothing outside the app is
 * needed. A compiled launcher (not a shell script) so the app's main
 * executable is a signed Mach-O, as notarization expects. */
#include <libgen.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
  char raw[PATH_MAX], exe[PATH_MAX], contents[PATH_MAX], res[PATH_MAX];
  uint32_t size = sizeof(raw);
  if (_NSGetExecutablePath(raw, &size) != 0 || realpath(raw, exe) == NULL) {
    fprintf(stderr, "punakyna: cannot locate the app bundle\n");
    return 70;
  }
  snprintf(contents, sizeof(contents), "%s/..", dirname(exe));
  snprintf(res, sizeof(res), "%s/Resources", contents);

  char lib[PATH_MAX], dict[PATH_MAX], python[PATH_MAX];
  snprintf(lib, sizeof(lib), "%s/voikko/lib", res);
  snprintf(dict, sizeof(dict), "%s/voikko/dict", res);
  snprintf(python, sizeof(python), "%s/python/bin/python3", res);
  setenv("PUNAKYNA_LIBVOIKKO_PATH", lib, 1);
  setenv("PUNAKYNA_VOIKKO_DICTIONARY_PATH", dict, 1);
  unsetenv("PYTHONHOME");
  unsetenv("PYTHONPATH");

  /* python3 -I -B -m punakyna <args>: -I ignores the user's site-packages
   * and PYTHON* variables, so a local Python setup cannot change the app;
   * -B never writes bytecode into the signed bundle (that would break its
   * signature). Bytecode is precompiled at build time. */
  char **args = calloc((size_t)argc + 5, sizeof(char *));
  if (!args) return 71;
  args[0] = python;
  args[1] = "-I";
  args[2] = "-B";
  args[3] = "-m";
  args[4] = "punakyna";
  for (int i = 1; i < argc; i++) args[i + 4] = argv[i];
  execv(python, args);
  perror("punakyna: cannot start the bundled Python");
  return 72;
}
