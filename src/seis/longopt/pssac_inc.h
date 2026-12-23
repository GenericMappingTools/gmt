/*--------------------------------------------------------------------
 *
 *	Copyright (c) 1991-2026 by the GMT Team (https://www.generic-mapping-tools.org/team.html)
 *	See LICENSE.TXT file for copying and redistribution conditions.
 *
 *	This program is free software; you can redistribute it and/or modify
 *	it under the terms of the GNU Lesser General Public License as published by
 *	the Free Software Foundation; version 3 or any later version.
 *
 *	This program is distributed in the hope that it will be useful,
 *	but WITHOUT ANY WARRANTY; without even the implied warranty of
 *	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 *	GNU Lesser General Public License for more details.
 *
 *	Contact info: www.generic-mapping-tools.org
 *--------------------------------------------------------------------*/

#ifndef PSSAC_INC_H
#define PSSAC_INC_H

/* Translation table from long to short module options, directives and modifiers */

static struct GMT_KEYWORD_DICTIONARY module_kw[] = { /* Local options for this module */
	/* separator, short_option, long_option,
		  short_directives,    long_directives,
		  short_modifiers,     long_modifiers,
		  transproc_mask */
	{ 0, 'C', "timewindow",        "", "", "", "",
		  GMT_TP_STANDARD },
	{ 0, 'D', "offset",            "", "", "", "",
		  GMT_TP_STANDARD },
	{ 0, 'E', "profile",
	          "a,b,k,d,n,u",       "azimuth,backazimuth,epicenterkm,epicenterdeg,tracenum,userdef",
	          "",                  "",
		  GMT_TP_STANDARD },
	{ 0, 'F', "preprocess",        "", "", "", "",
		  GMT_TP_STANDARD },
	{ 0, 'G', "paint",
	          "p,n",               "positive,negative",
	          "g,t,z",             "fill,timewindow,zeroline",
		  GMT_TP_STANDARD },
	{ 0, 'M', "vertscale",         "", "", "", "",
		  GMT_TP_STANDARD },
	{ 0, 'N', "noclip",            "", "", "", "",
		  GMT_TP_STANDARD },
	{ 0, 'Q', "vertical",          "", "", "", "",
		  GMT_TP_STANDARD },
	{ 0, 'S', "timescale",
	          "i",                 "inverse",
	          "",                  "",
		  GMT_TP_STANDARD },
	{ 0, 'T', "timeadjust",
	          "",                  "",
	          "t,r,s",             "align,reducevel,shift",
		  GMT_TP_STANDARD },
	{ 0, 'W', "pen",               "", "", "", "",
		  GMT_TP_STANDARD },
	{ 0, '\0', "", "", "", "", "", 0}  /* End of list marked with empty option and strings */
};

#endif  /* !PSSAC_INC_H */
