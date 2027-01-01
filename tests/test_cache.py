"""Compile Mesa's disk_cache_enabled() for Android and check when the shader cache is on.

Usage: python3 tests/test_cache.py MESA_DIR ...
"""
from pathlib import Path
import subprocess
import sys
import tempfile

CODE = '''
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define DETECT_OS_ANDROID %d
static bool user = true;
static bool __normal_user(void) { return user; }
static __attribute__((unused)) const char *os_get_option(const char *name) { return getenv(name); }
static __attribute__((unused)) const char *os_get_option_secure(const char *name) { return getenv(name); }
static bool debug_get_bool_option(const char *name, bool fallback)
{
   const char *value = getenv(name);
   return value ? !strcmp(value, "true") : fallback;
}
%s
static int failed;
static void expect(bool enabled, const char *name, const char *value, const char *disable)
{
   const char *names[] = {"MESA_SHADER_CACHE_DIR", "XDG_CACHE_HOME", "HOME", "MESA_SHADER_CACHE_DISABLE"};
   for (int i = 0; i < 4; i++)
      unsetenv(names[i]);
   if (name)
      setenv(name, value, 1);
   if (disable)
      setenv("MESA_SHADER_CACHE_DISABLE", disable, 1);
   if (disk_cache_enabled() != enabled) {
      printf("FAIL android=%%d %%s=%%s disable=%%s user=%%d: expected %%d\\n", DETECT_OS_ANDROID,
             name ? name : "", name ? value : "", disable ? disable : "", user, enabled);
      failed = 1;
   }
}
int main(void)
{
   const bool android = DETECT_OS_ANDROID;
   /* Apps have no usable home directory. A launcher has to name a folder. */
   expect(!android, NULL, NULL, NULL);
   expect(!android, "HOME", "/", NULL);
   expect(!android, "XDG_CACHE_HOME", "", NULL);
   expect(true, NULL, NULL, "false");
   /* The path comes from the first variable that is set, even to nothing. */
   unsetenv("MESA_SHADER_CACHE_DISABLE");
   setenv("MESA_SHADER_CACHE_DIR", "", 1);
   setenv("XDG_CACHE_HOME", "/data/cache", 1);
   if (android && disk_cache_enabled()) {
      puts("FAIL cache enabled with an empty MESA_SHADER_CACHE_DIR");
      failed = 1;
   }
   const char *dirs[] = {"MESA_SHADER_CACHE_DIR", "XDG_CACHE_HOME"};
   for (int i = 0; i < 2; i++) {
      expect(true, dirs[i], "/data/cache", NULL);
      expect(true, dirs[i], "/data/cache", "false");
      expect(false, dirs[i], "/data/cache", "true");
      user = false;
      expect(false, dirs[i], "/data/cache", "false");
      user = true;
   }
   return failed;
}
'''


def main(mesa):
    source = (mesa / 'src/util/disk_cache_os.c').read_text()
    start = source.index('bool\ndisk_cache_enabled()')
    function = source[start:source.index('\n}', start) + 2]
    with tempfile.TemporaryDirectory() as tmp:
        for android in (1, 0):
            src = Path(tmp) / 'cache.c'
            src.write_text(CODE % (android, function))
            exe = src.with_suffix('.test')
            subprocess.run(['cc', '-std=gnu11', '-Wall', src, '-o', exe], check=True)
            subprocess.run([exe], check=True)
    print(mesa, 'shader cache default checks passed')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for directory in sys.argv[1:]:
        main(Path(directory))
