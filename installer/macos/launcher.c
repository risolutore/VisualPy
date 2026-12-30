/* VisualPy.app: runs the Studio on the Python runtime in Contents/Resources.
 *
 * Python runs inside this process, so that macOS shows the name and icon of VisualPy. The Run and
 * Compile commands start the complete interpreter of the same runtime, named in sys.executable.
 */
#include <Python.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define MAX_LOG_BYTES (1024 * 1024)

/* Apps opened from the Finder have no terminal: keep their messages in a file. */
static void open_log(void)
{
    const char *home = getenv("HOME");
    char path[PATH_MAX];
    struct stat info;
    if (home == NULL || isatty(STDERR_FILENO))
        return;
    snprintf(path, sizeof path, "%s/Library/Logs/VisualPy", home);
    mkdir(path, 0755);
    snprintf(path, sizeof path, "%s/Library/Logs/VisualPy/studio.log", home);
    if (stat(path, &info) == 0 && info.st_size > MAX_LOG_BYTES)
        unlink(path);
    if (freopen(path, "a", stderr) != NULL)
        dup2(STDERR_FILENO, STDOUT_FILENO);
}

int main(int argc, char **argv)
{
    char found[PATH_MAX], executable[PATH_MAX], python[PATH_MAX];
    uint32_t size = sizeof found;
    if (_NSGetExecutablePath(found, &size) != 0 || realpath(found, executable) == NULL)
        return 1;
    *strrchr(executable, '/') = '\0'; /* Contents/MacOS */
    *strrchr(executable, '/') = '\0'; /* Contents */
    snprintf(python, sizeof python, "%s/Resources/visualpy-runtime/bin/python3", executable);
    open_log();

    /* Another Python on this computer must not leak into the Studio or the projects it runs */
    unsetenv("PYTHONHOME");
    unsetenv("PYTHONPATH");
    unsetenv("VIRTUAL_ENV");
    setenv("PYTHONNOUSERSITE", "1", 1);

    PyStatus status;
    PyPreConfig preconfig;
    PyPreConfig_InitPythonConfig(&preconfig);
    preconfig.utf8_mode = 1;
    status = Py_PreInitialize(&preconfig);
    if (PyStatus_Exception(status))
        Py_ExitStatusException(status);

    PyConfig config;
    PyConfig_InitPythonConfig(&config);
    config.parse_argv = 0;
    /* Keeps the current folder out of the import path: a stray file there must not replace one of
     * the Studio's own modules */
    config.safe_path = 1;
    status = PyConfig_SetBytesArgv(&config, argc, argv);
    if (!PyStatus_Exception(status))
        status = PyConfig_SetBytesString(&config, &config.program_name, python);
    if (!PyStatus_Exception(status))
        status = PyConfig_SetString(&config, &config.run_module, L"visualpy_studio.main");
    if (!PyStatus_Exception(status))
        status = Py_InitializeFromConfig(&config);
    PyConfig_Clear(&config);
    if (PyStatus_Exception(status))
        Py_ExitStatusException(status);
    return Py_RunMain();
}
