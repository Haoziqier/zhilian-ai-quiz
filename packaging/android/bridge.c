/* Small CPython stable API bridge. All calls run on a single fixed Java worker. */
#include <jni.h>
typedef struct _object PyObject;
extern void Py_InitializeEx(int);
extern PyObject *PyImport_ImportModule(const char *);
extern PyObject *PyObject_CallMethod(PyObject *, const char *, const char *, ...);
extern char *PyBytes_AsString(PyObject *);
extern long PyBytes_Size(PyObject *);
extern void Py_DecRef(PyObject *);
extern void PyErr_Print(void);
static PyObject *service;

JNIEXPORT jboolean JNICALL Java_io_github_haoziqier_zhilian_Main_boot(JNIEnv *env, jclass cls) {
    Py_InitializeEx(0);
    service = PyImport_ImportModule("server.local");
    if (!service) PyErr_Print();
    return service != 0;
}

JNIEXPORT jbyteArray JNICALL Java_io_github_haoziqier_zhilian_Main_call(
        JNIEnv *env, jclass cls, jbyteArray input) {
    if (!service) return 0;
    jsize n = (*env)->GetArrayLength(env, input);
    jbyte *raw = (*env)->GetByteArrayElements(env, input, 0);
    if (!raw) return 0;
    PyObject *out = PyObject_CallMethod(service, "android_request", "y#", raw, (long)n);
    (*env)->ReleaseByteArrayElements(env, input, raw, JNI_ABORT);
    if (!out) {
        PyErr_Print();
        return 0;
    }
    jsize size = (jsize)PyBytes_Size(out);
    jbyteArray result = (*env)->NewByteArray(env, size);
    if (result) (*env)->SetByteArrayRegion(env, result, 0, size, (jbyte *)PyBytes_AsString(out));
    Py_DecRef(out);
    return result;
}
