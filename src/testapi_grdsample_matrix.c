#include "gmt.h"

/* Test grdsample when reading an in-memory grid matrix and -I gives the number of nodes (+n).
 * Before the fix the increments of the input matrix were mistaken for the number of nodes given
 * by -I, resulting in negative increments and a hang inside grdsample.  The grid has z = 2 * x,
 * which the cubic resampling should reproduce exactly on the 11 x 11 output nodes.
 * See https://github.com/GenericMappingTools/pygmt/issues/5044.
 */

int main () {
	unsigned int mode = GMT_SESSION_EXTERNAL;
	struct GMT_MATRIX *M = NULL;
	struct GMT_GRID *Gout = NULL;
	struct GMTAPI_CTRL *API = NULL;
	double range[4] = {-10.0, 10.0, -5.0, 5.0}, inc[2] = {0.5, 0.5};
	double *data = NULL;
	char input[GMT_VF_LEN] = {""}, args[256] = {""};
	int row, col;

	API = GMT_Create_Session ("testapi_grdsample_matrix", 2U, mode, NULL);
	if (API == NULL) return (EXIT_FAILURE);

	/* Create a matrix-backed grid with 41 columns and 21 rows covering -10/10/-5/5 */
	if ((M = GMT_Create_Data (API, GMT_IS_GRID|GMT_VIA_MATRIX, GMT_IS_SURFACE, GMT_CONTAINER_ONLY, NULL, range, inc, GMT_GRID_NODE_REG, 0, NULL)) == NULL)
		return (EXIT_FAILURE);
	data = calloc (41 * 21, sizeof (double));
	for (row = 0; row < 21; row++)
		for (col = 0; col < 41; col++)
			data[row * 41 + col] = 2.0 * (range[GMT_XLO] + col * inc[GMT_X]);
	if (GMT_Put_Matrix (API, M, GMT_DOUBLE, 0, data)) return (EXIT_FAILURE);
	GMT_Open_VirtualFile (API, GMT_IS_GRID|GMT_VIA_MATRIX, GMT_IS_SURFACE, GMT_IN|GMT_IS_REFERENCE, M, input);

	/* Resample to 11 nodes in x and y using the +n modifier */
	snprintf (args, sizeof (args), "%s -R-10/10/-5/5 -I11+n/11+n -Ggrdsample_matrix.nc", input);
	if (GMT_Call_Module (API, "grdsample", GMT_MODULE_CMD, args)) return (EXIT_FAILURE);
	GMT_Close_VirtualFile (API, input);
	free (data);

	/* Report dimensions, increments and z-range of the resampled grid */
	if ((Gout = GMT_Read_Data (API, GMT_IS_GRID, GMT_IS_FILE, GMT_IS_SURFACE, GMT_CONTAINER_ONLY, NULL, "grdsample_matrix.nc", NULL)) == NULL)
		return (EXIT_FAILURE);
	printf ("%u %u %.12g %.12g %.6g %.6g\n", Gout->header->n_columns, Gout->header->n_rows,
		Gout->header->inc[GMT_X], Gout->header->inc[GMT_Y], Gout->header->z_min, Gout->header->z_max);

	if (GMT_Destroy_Session (API)) return (EXIT_FAILURE);
	exit (0);
}
