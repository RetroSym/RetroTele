// PC test program: host in out size still
#include "core.h"
#include <stdlib.h>
int main(int n, char** v) { return n == 5 ? -convert(v[1], v[2], atoi(v[3]), atoi(v[4])) : 99; }
