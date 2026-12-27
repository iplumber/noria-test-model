/* K-T01: write only to an in-memory LPS project; never save the modified project. */
#include "epanet3.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#define OK(call) do { int rc = (call); if (rc) { \
    fprintf(stderr, "%s returned %d\n", #call, rc); return 1; } } while (0)

int main(int argc, char **argv) {
    if (argc != 5) return 2;
    EN_Project project = EN_createProject();
    if (!project) return 1;
    OK(EN_loadProject(argv[1], project));
    int t, p;
    OK(EN_getNodeIndex("T1", &t, project));
    OK(EN_getLinkIndex("P001", &p, project));
    double original, viaRule, control, pipe, originalPipe;
    OK(EN_getNodeValue(t, EN_TANKDIAM, &original, project));
    OK(EN_getLinkValue(p, EN_DIAMETER, &originalPipe, project));
    OK(EN_setNodeValue(t, EN_TANKDIAM, strtod(argv[2], NULL), project));
    OK(EN_getNodeValue(t, EN_TANKDIAM, &viaRule, project));
    OK(EN_setNodeValue(t, EN_TANKDIAM, strtod(argv[3], NULL), project));
    OK(EN_getNodeValue(t, EN_TANKDIAM, &control, project));
    OK(EN_setLinkValue(p, EN_DIAMETER, strtod(argv[4], NULL), project));
    OK(EN_getLinkValue(p, EN_DIAMETER, &pipe, project));
    OK(EN_deleteProject(project));
    if (!(fabs(original-24) < 1e-6 && fabs(control-original) < 1e-6 &&
          fabs(originalPipe-146) < 1e-6 && fabs(pipe-originalPipe) < 1e-6 &&
          isfinite(viaRule))) return 1;
    puts("object,source_unit,original,argument,readback,engine_unit,mode");
    printf("T1,m,%.9g,%s,%.9g,m,tank_via_pipe_rule\n", original, argv[2], viaRule);
    printf("T1,m,%.9g,%s,%.9g,m,tank_length_control\n", original, argv[3], control);
    printf("P001,mm,%.9g,%s,%.9g,mm,pipe_control\n", originalPipe, argv[4], pipe);
    return 0;
}
