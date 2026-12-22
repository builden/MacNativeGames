#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "runtime.h"
#include "ipc.h"

static jmp_buf failed;
static const char *failure;
static const char *registered_name;
static IpcHandler registered_handler;
static IpcOpen registered_open;

_Noreturn void runtime_fail(const char *message) {
    failure = message;
    longjmp(failed, 1);
}

_Noreturn void ipc_unimplemented(const IpcSession *session, const IpcRequest *request) {
    (void)session;
    (void)request;
    runtime_fail("IPC command not implemented");
}

void ipc_out(IpcResponse *response, const void *value, uint32_t size) {
    assert(response->data_size + size <= sizeof response->data);
    memcpy(response->data + response->data_size, value, size);
    response->data_size += size;
}

void runtime_ipc_register(const char *name, IpcHandler handler, IpcOpen open, void (*close)(void *)) {
    (void)close;
    registered_name = name;
    registered_handler = handler;
    registered_open = open;
}

#include "../runtime/fs_proxy.c"

static void expect_failure(IpcSession *session, IpcRequest *request, const char *message) {
    failure = NULL;
    if (!setjmp(failed)) {
        IpcResponse response = {0};
        registered_handler(session, request, &response);
        assert(!"expected FSP request to fail");
    }
    assert(failure && !strcmp(failure, message));
}

int main(void) {
    assert(registered_name && !strcmp(registered_name, "fsp-srv"));
    assert(registered_handler && registered_open);

    IpcSession session = {.name = "fsp-srv", .handler = registered_handler, .state = registered_open()};
    IpcRequest request = {.cmd = 1005};
    expect_failure(&session, &request, "FSP request before Initialize");

    request = (IpcRequest){.cmd = 1, .data_size = 8};
    expect_failure(&session, &request, "FSP Initialize requires PID and process placeholder");

    request.has_pid = 1;
    request.pid = 1234;
    IpcResponse response = {0};
    registered_handler(&session, &request, &response);
    assert(((Proxy *)session.state)->initialized && ((Proxy *)session.state)->pid == 1234);

    request = (IpcRequest){.cmd = 1005};
    response = (IpcResponse){0};
    registered_handler(&session, &request, &response);
    assert(response.data_size == sizeof(uint32_t));
    assert(*(const uint32_t *)response.data == 0);

    request.cmd = 0;
    expect_failure(&session, &request, "IPC command not implemented");
    free(session.state);
    puts("Tomodachi fsp-srv registration, initialization and access-log mode tests passed");
}
