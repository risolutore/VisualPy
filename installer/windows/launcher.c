/* VisualPy.exe: starts the Studio with the Python runtime installed next to it.
 *
 * The Studio is not frozen into this file. It runs on a complete Python, so the Run and Compile
 * commands can use that same interpreter for the user's projects.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

#define PATH_CHARS 32768 /* Longest path and command line that Windows accepts */
#define MAX_LOG_BYTES (1024 * 1024)

static wchar_t app_dir[PATH_CHARS];
static wchar_t python[PATH_CHARS];
static wchar_t log_path[PATH_CHARS];
static wchar_t command[PATH_CHARS];
static wchar_t message[PATH_CHARS];

static int fail(const wchar_t *text, const wchar_t *detail)
{
    swprintf(message, PATH_CHARS, L"%ls\n\n%ls", text, detail);
    MessageBoxW(NULL, message, L"VisualPy Studio", MB_ICONERROR | MB_SETFOREGROUND);
    return 1;
}

/* The arguments given to VisualPy.exe, exactly as they were quoted by the caller. */
static const wchar_t *own_arguments(void)
{
    const wchar_t *p = GetCommandLineW();
    BOOL quoted = FALSE;
    for (; *p && (quoted || (*p != L' ' && *p != L'\t')); p++)
        if (*p == L'"')
            quoted = !quoted;
    while (*p == L' ' || *p == L'\t')
        p++;
    return p;
}

/* Several Studio windows may share the log, so it is appended to and restarted only when large. */
static HANDLE open_log(void)
{
    SECURITY_ATTRIBUTES inheritable = {sizeof inheritable, NULL, TRUE};
    WIN32_FILE_ATTRIBUTE_DATA info;
    wchar_t base[PATH_CHARS / 2];
    DWORD length = GetEnvironmentVariableW(L"LOCALAPPDATA", base, PATH_CHARS / 2);
    if (length == 0 || length >= PATH_CHARS / 2)
        return INVALID_HANDLE_VALUE;

    swprintf(log_path, PATH_CHARS, L"%ls\\VisualPy", base);
    CreateDirectoryW(log_path, NULL);
    wcscat(log_path, L"\\logs");
    CreateDirectoryW(log_path, NULL);
    wcscat(log_path, L"\\studio.log");
    if (GetFileAttributesExW(log_path, GetFileExInfoStandard, &info) &&
        (info.nFileSizeHigh || info.nFileSizeLow > MAX_LOG_BYTES))
        DeleteFileW(log_path);
    return CreateFileW(log_path, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE,
                       &inheritable, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR arguments, int show)
{
    (void)instance, (void)previous, (void)arguments;

    DWORD length = GetModuleFileNameW(NULL, app_dir, PATH_CHARS);
    if (length == 0 || length >= PATH_CHARS - 64)
        return fail(L"VisualPy could not start.", L"The installation path is not valid.");
    *wcsrchr(app_dir, L'\\') = L'\0';
    swprintf(python, PATH_CHARS, L"%ls\\visualpy-runtime\\python.exe", app_dir);
    if (GetFileAttributesW(python) == INVALID_FILE_ATTRIBUTES)
        return fail(L"A VisualPy file is missing. Please reinstall VisualPy.", python);

    /* Another Python on this computer must not leak into the Studio or the projects it runs */
    SetEnvironmentVariableW(L"PYTHONHOME", NULL);
    SetEnvironmentVariableW(L"PYTHONPATH", NULL);
    SetEnvironmentVariableW(L"VIRTUAL_ENV", NULL);
    SetEnvironmentVariableW(L"PYTHONNOUSERSITE", L"1");

    /* -P keeps the current folder out of the import path: a stray file there must not replace
     * one of the Studio's own modules. */
    if (swprintf(command, PATH_CHARS, L"\"%ls\" -P -X utf8 -m visualpy_studio.main %ls", python,
                 own_arguments()) < 0)
        return fail(L"VisualPy could not start.", L"The command line is too long.");

    HANDLE log = open_log();
    STARTUPINFOW startup = {.cb = sizeof startup};
    BOOL has_log = log != INVALID_HANDLE_VALUE;
    startup.dwFlags = STARTF_USESHOWWINDOW | (has_log ? STARTF_USESTDHANDLES : 0);
    startup.wShowWindow = (WORD)show;
    if (has_log)
        startup.hStdOutput = startup.hStdError = log;

    PROCESS_INFORMATION process;
    if (!CreateProcessW(python, command, NULL, NULL, has_log, CREATE_NO_WINDOW, NULL, NULL,
                        &startup, &process))
        return fail(L"VisualPy could not start. Please reinstall VisualPy.", python);

    /* Waiting is what makes it possible to report a crash instead of failing in silence */
    AllowSetForegroundWindow(process.dwProcessId);
    WaitForSingleObject(process.hProcess, INFINITE);
    DWORD exit_code = 1;
    GetExitCodeProcess(process.hProcess, &exit_code);
    if (exit_code != 0)
        return fail(L"VisualPy closed because of an error. Details are in:", log_path);
    return 0;
}
