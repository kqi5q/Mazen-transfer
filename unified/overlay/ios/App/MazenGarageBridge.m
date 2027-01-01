#import "MazenGarageBridge.h"
#import <Python/Python.h>
#include <stdlib.h>
#include <signal.h>

static BOOL addPath(PyConfig *config, NSString *path) {
    wchar_t *wide = Py_DecodeLocale(path.UTF8String, NULL);
    if (!wide) return NO;
    PyStatus status = PyWideStringList_Append(&config->module_search_paths, wide);
    PyMem_RawFree(wide);
    return !PyStatus_Exception(status);
}
void MazenGarageRun(NSString *dataDirectory, NSString *token, NSString *xenoToken) {
    @autoreleasepool {
        signal(SIGPIPE, SIG_IGN);
        NSString *resources = NSBundle.mainBundle.resourcePath;
        NSString *home = [resources stringByAppendingPathComponent:@"python"];
        NSString *stdlib = [home stringByAppendingPathComponent:@"lib/python3.13"];
        setenv("LANG", [NSString stringWithFormat:@"%@.UTF-8",NSLocale.currentLocale.localeIdentifier].UTF8String,1);
        setenv("MAZEN_GARAGE_DATA",dataDirectory.UTF8String,1);
        setenv("MAZEN_GARAGE_TOKEN",token.UTF8String,1);
        setenv("MAZEN_XENO_TOKEN",xenoToken.UTF8String,1);
        PyPreConfig pre;
        PyPreConfig_InitIsolatedConfig(&pre);
        pre.utf8_mode=1; pre.configure_locale=1;
        PyStatus status=Py_PreInitialize(&pre);
        if (PyStatus_Exception(status)) { NSLog(@"MAZEN editor Python preinit failed"); return; }
        PyConfig config;
        PyConfig_InitIsolatedConfig(&config);
        // Python runs on a dedicated worker, never installs process signal handlers.
        config.install_signal_handlers=0;
        config.buffered_stdio=0; config.write_bytecode=0; config.module_search_paths_set=1;
        status=PyConfig_SetBytesString(&config,&config.home,home.UTF8String);
        if (!PyStatus_Exception(status)) {
            status=PyConfig_SetBytesString(&config,&config.program_name,NSBundle.mainBundle.executablePath.UTF8String);
        }
        if (!PyStatus_Exception(status)) {
            status=PyConfig_SetBytesString(&config,&config.executable,NSBundle.mainBundle.executablePath.UTF8String);
        }
        if (PyStatus_Exception(status) ||
            !addPath(&config,stdlib) ||
            !addPath(&config,[stdlib stringByAppendingPathComponent:@"lib-dynload"]) ||
            !addPath(&config,[resources stringByAppendingPathComponent:@"app"])) {
            PyConfig_Clear(&config); NSLog(@"MAZEN editor Python configuration failed"); return;
        }
        status=Py_InitializeFromConfig(&config);
        PyConfig_Clear(&config);
        if (PyStatus_Exception(status)) { NSLog(@"MAZEN editor Python initialization failed"); return; }
        PyObject *site=PyImport_ImportModule("site");
        PyObject *sitePath=PyUnicode_FromString([resources stringByAppendingPathComponent:@"app_packages"].UTF8String);
        PyObject *result=site && sitePath ? PyObject_CallMethod(site,"addsitedir","O",sitePath) : NULL;
        Py_XDECREF(sitePath); Py_XDECREF(site);
        if (!result) { PyErr_Clear(); NSLog(@"MAZEN editor package setup failed"); return; }
        Py_DECREF(result);
        PyObject *module=PyImport_ImportModule("garagemobile.unified");
        result=module ? PyObject_CallMethod(module,"run",NULL) : NULL;
        Py_XDECREF(module);
        if (!result) {
            // Only a generic error is logged; the server's session token never appears here.
            PyErr_Clear(); NSLog(@"MAZEN editor stopped before readiness");
        }
        Py_XDECREF(result);
    }
}
