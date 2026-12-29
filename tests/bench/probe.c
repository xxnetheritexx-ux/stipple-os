/* Test program: what can a Windows program reach?   probe.exe <name> [seconds to wait] [port]   writes C:\<name>.txt
   x86_64-w64-mingw32-gcc -s -Os -mwindows probe.c -o probe.exe -lws2_32 */
#include <winsock2.h>
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

static const char *look(const char *path) {
  HANDLE f = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, 0, OPEN_EXISTING, 0, 0);
  if (f == INVALID_HANDLE_VALUE) return "no";
  CloseHandle(f); return "yes";
}
static const char *change(const char *path) {
  HANDLE f = CreateFileA(path, GENERIC_WRITE, FILE_SHARE_READ, 0, CREATE_ALWAYS, 0, 0);
  if (f == INVALID_HANDLE_VALUE) return "no";
  CloseHandle(f); return "yes";
}
static const char *dial(int port) {
  WSADATA w; WSAStartup(MAKEWORD(2, 2), &w);
  SOCKET s = socket(AF_INET, SOCK_STREAM, 0);
  struct sockaddr_in to = {0}; to.sin_family = AF_INET; to.sin_port = htons(port); to.sin_addr.s_addr = inet_addr("127.0.0.1");
  return connect(s, (struct sockaddr *)&to, sizeof to) == 0 ? "yes" : "no";
}
int WINAPI WinMain(HINSTANCE a, HINSTANCE b, LPSTR line, int s) {
  char out[MAX_PATH], me[MAX_PATH], beside[MAX_PATH], where[MAX_PATH];
  const char *name = __argc > 1 ? __argv[1] : "probe";
  int wait = __argc > 2 ? atoi(__argv[2]) : 0, port = __argc > 3 ? atoi(__argv[3]) : 0;
  HANDLE once = CreateEventA(0, FALSE, FALSE, "stipple-probe"); int others = GetLastError() == ERROR_ALREADY_EXISTS;
  GetModuleFileNameA(0, me, MAX_PATH); strcpy(beside, me); strcpy(strrchr(beside, '\\') + 1, "written.txt"); GetCurrentDirectoryA(MAX_PATH, where);
  snprintf(out, sizeof out, "C:\\%s.txt", name);
  FILE *f = fopen(out, "w");
  fprintf(f, "secret=%s\nchange=%s\nkeys=%s\nsystem=%s\nbeside=%s\nnet=%s\ntogether=%s\n", look("Z:\\home\\tester\\Documents\\secret.txt"), change("Z:\\home\\tester\\Documents\\new.txt"),
          look("Z:\\home\\tester\\.ssh\\id_test"), look("Z:\\etc\\os-release"), change(beside), port ? dial(port) : "-", others ? "yes" : "no");
  fclose(f);
  if (wait) Sleep(wait * 1000);
  (void)once; return 0;
}
