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
/*
 * Locate the Typst executable (https://typst.app) and, only when the user asks for it
 * via gmt --install-typst, download and install it.
 *
 * Version:	6 API
 *
 * Functions:
 *	gmt_find_typst		Find the typst executable
 *	gmt_install_typst	Download, verify and install the typst executable
 */

#include "gmt_dev.h"
#include "sha256.h"
#include <sys/stat.h>
#include <curl/curl.h>
#ifdef WIN32
#include <windows.h>
#define TYPST_EXE "typst.exe"
#else
#include <sys/utsname.h>
#define TYPST_EXE "typst"
#endif

/* GitHub describes the latest Typst release here, including the SHA-256 checksum of each file.  Because of
 * this, GMT holds no version numbers, sizes or checksums and never needs an update when Typst has one. */
#define TYPST_LATEST	"https://api.github.com/repos/typst/typst/releases/latest"
#define TYPST_FILES	"https://github.com/typst/typst/releases/download/"

static struct GMTTYPST_SYSTEM {
	const char *system, *machine;	/* As reported by uname, except we use Windows, x86_64 and arm64 for Windows */
	const char *folder;		/* Name of archive without extension, also the folder inside the archive */
} gmttypst_system[] = {
	{"Windows", "x86_64",  "typst-x86_64-pc-windows-msvc"},
	{"Windows", "arm64",   "typst-aarch64-pc-windows-msvc"},
	{"Darwin",  "arm64",   "typst-aarch64-apple-darwin"},
	{"Darwin",  "x86_64",  "typst-x86_64-apple-darwin"},
	{"Linux",   "x86_64",  "typst-x86_64-unknown-linux-musl"},
	{"Linux",   "aarch64", "typst-aarch64-unknown-linux-musl"},
	{"Linux",   "armv7l",  "typst-armv7-unknown-linux-musleabi"},
	{"Linux",   "riscv64", "typst-riscv64gc-unknown-linux-gnu"},
	{NULL, NULL, NULL}
};

struct GMTTYPST_RELEASE {	/* What we need to know about the file to download */
	char version[GMT_LEN32];
	char name[GMT_LEN128];		/* Name of the archive */
	char url[GMT_LEN256];
	char sha256[GMT_LEN128];
	double size;			/* Size of the archive in bytes */
};

struct GMTTYPST_TEXT {	/* Text received from the server */
	char *text;
	size_t length;
};

GMT_LOCAL bool gmttypst_is_file(const char *path) {
	/* True if path is a regular file that we may execute */
	struct stat S;
	if (stat(path, &S) || (S.st_mode & S_IFMT) != S_IFREG) return false;
#ifdef WIN32
	return true;	/* Here the extension decides */
#else
	return (access(path, X_OK) == 0);
#endif
}

GMT_LOCAL bool gmttypst_in_path(char *where) {
	/* Search the directories in PATH for typst without having to run it */
	size_t length, k;
	char file[PATH_MAX] = {""};
	const char *p = getenv("PATH"), *stop;
#ifdef WIN32
	const char separator = ';', *name[] = {"typst.exe", "typst.cmd", "typst.bat", NULL};
#else
	const char separator = ':', *name[] = {"typst", NULL};
#endif
	for (; p && *p; p = (*stop) ? stop + 1 : stop) {
		if ((stop = strchr(p, separator)) == NULL) stop = p + strlen(p);
		length = (size_t)(stop - p);
		if (length > 1 && p[0] == '\"' && p[length-1] == '\"') {	/* Windows allows quoted directories */
			length -= 2;
			p++;
		}
		if (length == 0 || length >= PATH_MAX - GMT_LEN16) continue;
		for (k = 0; name[k]; k++) {
			snprintf(file, PATH_MAX, "%.*s/%s", (int)length, p, name[k]);
			if (gmttypst_is_file(file)) {
				strcpy(where, file);
				return true;
			}
		}
	}
	return false;
}

bool gmt_find_typst(struct GMT_CTRL *GMT, char *path) {
	/* Find the typst executable and place its full name in path, which must hold PATH_MAX characters.
	 * One in the user's search path always wins over one that was installed by gmt --install-typst.
	 * When GMT is called from other languages bindir can be that of the other program, hence we also look
	 * relative to the directory of the GMT library. */
	unsigned int k;
	char file[PATH_MAX+GMT_LEN16] = {""};
	const char *dir[4] = {GMT->init.runtime_bindir, GMT->init.runtime_libdir, GMT->init.runtime_libdir, GMT->session.USERDIR};
	const char *subdir[4] = {"", "", "/../bin", "/bin"};

	if (gmttypst_in_path(path)) return true;
	for (k = 0; k < 4; k++) {
		if (dir[k] == NULL || dir[k][0] == '\0') continue;
		snprintf(file, sizeof(file), "%s%s/%s", dir[k], subdir[k], TYPST_EXE);
		if (strlen(file) < PATH_MAX && gmttypst_is_file(file)) {
			strcpy(path, file);
			return true;
		}
	}
	return false;
}

GMT_LOCAL bool gmttypst_version(const char *exe, int *major, int *minor) {
	/* Run typst to get its version; return false if that is not possible */
	bool ok = false;
	char cmd[PATH_MAX+GMT_LEN64] = {""}, line[GMT_LEN128] = {""};
	FILE *fp = NULL;
#ifdef WIN32	/* The extra outer quotes are needed since cmd.exe strips the first and last one */
	snprintf(cmd, sizeof(cmd), "\"\"%s\" --version 2> NUL\"", exe);
#else
	snprintf(cmd, sizeof(cmd), "'%s' --version 2> /dev/null", exe);
#endif
	if ((fp = popen(cmd, "r")) == NULL) return false;
	if (fgets(line, GMT_LEN128, fp)) ok = (sscanf(line, "typst %d.%d", major, minor) == 2);
	pclose(fp);
	return ok;
}

GMT_LOCAL struct GMTTYPST_SYSTEM *gmttypst_this_system(char *name, size_t length) {
	/* Find the archive for this computer, or NULL if there is none.  The name is for messages */
	struct GMTTYPST_SYSTEM *A = NULL;
	const char *system, *machine;
#ifdef WIN32
	SYSTEM_INFO info;
	GetNativeSystemInfo(&info);	/* The computer and not how GMT was built */
	system = "Windows";
	switch (info.wProcessorArchitecture) {
		case PROCESSOR_ARCHITECTURE_AMD64: machine = "x86_64";	break;
		case 12 /* PROCESSOR_ARCHITECTURE_ARM64, not in old SDKs */: machine = "arm64";	break;
		default: machine = "unknown";	break;
	}
#else
	struct utsname info;
	if (uname(&info) < 0) {
		snprintf(name, length, "unknown");
		return NULL;
	}
	system = info.sysname;	machine = info.machine;
#endif
	snprintf(name, length, "%s %s", system, machine);
	for (A = gmttypst_system; A->system; A++)
		if (!strcmp(A->system, system) && !strcmp(A->machine, machine)) return A;
	return NULL;
}

GMT_LOCAL size_t gmttypst_receive(void *data, size_t size, size_t n, void *user) {
	/* Called by libcurl to add the received data to our text */
	struct GMTTYPST_TEXT *T = user;
	char *text = NULL;
	size *= n;
	if ((text = realloc(T->text, T->length + size + 1)) == NULL) return 0;	/* This makes libcurl stop */
	memcpy(&text[T->length], data, size);
	T->text = text;
	T->length += size;
	T->text[T->length] = '\0';
	return size;
}

GMT_LOCAL bool gmttypst_value(const char *json, const char *key, char *value, size_t length) {
	/* Get the value, a string or a number, of the first such key in the json text */
	char quoted[GMT_LEN64] = {""};
	size_t n;
	const char *p;
	snprintf(quoted, sizeof(quoted), "\"%s\"", key);
	if ((p = strstr(json, quoted)) == NULL) return false;
	p += strlen(quoted);
	p += strspn(p, ": \t\r\n");
	if (*p == '\"')
		n = strcspn(++p, "\"");
	else
		n = strspn(p, "0123456789");	/* Gives nothing for null */
	if (n == 0 || n >= length) return false;
	memcpy(value, p, n);
	value[n] = '\0';
	return true;
}

GMT_LOCAL int gmttypst_latest(struct GMTAPI_CTRL *API, const char *folder, struct GMTTYPST_RELEASE *R) {
	/* Ask GitHub about the latest Typst release and the archive for this system.
	 * The checksum we get here decides what we are willing to run.  Hence, unlike for the GMT data servers, we must
	 * verify that we are talking to the real server and cannot use gmt_download_file, which does not do that. */
	int error = GMT_RUNTIME_ERROR;
	char value[GMT_LEN128] = {""};
	const char *p = NULL;
	struct GMTTYPST_TEXT T = {NULL, 0};
	CURL *curl = NULL;
	CURLcode code;

	if (API->GMT->current.setting.auto_download == GMT_NO_DOWNLOAD) {
		GMT_Report(API, GMT_MSG_ERROR, "Remote download is currently deactivated\n");
		return GMT_RUNTIME_ERROR;
	}
	if ((curl = curl_easy_init()) == NULL) {
		GMT_Report(API, GMT_MSG_ERROR, "Failed to initiate curl - cannot obtain %s\n", TYPST_LATEST);
		return GMT_RUNTIME_ERROR;
	}
	curl_easy_setopt(curl, CURLOPT_URL, TYPST_LATEST);
	curl_easy_setopt(curl, CURLOPT_USERAGENT, "GMT/" GMT_PACKAGE_VERSION);	/* GitHub refuses requests without one */
	curl_easy_setopt(curl, CURLOPT_SSL_VERIFYPEER, 1L);
	curl_easy_setopt(curl, CURLOPT_SSL_VERIFYHOST, 2L);
#ifdef CURLSSLOPT_NATIVE_CA	/* Use the certificates of the system when libcurl can */
	curl_easy_setopt(curl, CURLOPT_SSL_OPTIONS, (long)CURLSSLOPT_NATIVE_CA);
#endif
	curl_easy_setopt(curl, CURLOPT_FAILONERROR, 1L);	/* We do not follow redirects */
	curl_easy_setopt(curl, CURLOPT_CONNECTTIMEOUT, 10L);
	curl_easy_setopt(curl, CURLOPT_TIMEOUT, 60L);
	curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, gmttypst_receive);
	curl_easy_setopt(curl, CURLOPT_WRITEDATA, &T);
	code = curl_easy_perform(curl);
	curl_easy_cleanup(curl);

	if (code != CURLE_OK) {
		GMT_Report(API, GMT_MSG_ERROR, "Unable to get the latest Typst release from %s [%s]\n", TYPST_LATEST, curl_easy_strerror(code));
		if (code == CURLE_HTTP_RETURNED_ERROR)
			GMT_Report(API, GMT_MSG_ERROR, "GitHub limits the number of requests per hour, so please try again later\n");
	}
	else {
		snprintf(value, sizeof(value), "\"%s.", folder);	/* The name of our archive, whatever its extension */
		if (T.text && gmttypst_value(T.text, "tag_name", R->version, sizeof(R->version)) && (p = strstr(T.text, value)) &&
			strcspn(p + 1, "\"") < sizeof(R->name) && gmttypst_value(p, "digest", value, sizeof(value)) &&
			!strncmp(value, "sha256:", 7U) && strlen(&value[7]) == 2*SHA256_BLOCK_SIZE &&
			gmttypst_value(p, "browser_download_url", R->url, sizeof(R->url)) && !strncmp(R->url, TYPST_FILES, strlen(TYPST_FILES))) {
			snprintf(R->name, sizeof(R->name), "%.*s", (int)strcspn(p + 1, "\""), p + 1);
			strcpy(R->sha256, &value[7]);
			if (gmttypst_value(p, "size", value, sizeof(value))) R->size = atof(value);
			/* The name becomes part of a command so make sure there are no surprises in it */
			if (strspn(R->name, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-") == strlen(R->name)) error = GMT_NOERROR;
		}
		if (error) GMT_Report(API, GMT_MSG_ERROR, "The latest Typst release has no file that GMT can use for this system (%s). "
			"See https://typst.app/open-source for other ways to install it.\n", folder);
	}
	free(T.text);
	return error;
}

GMT_LOCAL bool gmttypst_can_write(const char *dir) {
	/* Only creating a file tells if we can write in dir, since access does not know about Windows permissions */
	char file[PATH_MAX+GMT_LEN64] = {""};
	FILE *fp = NULL;
	snprintf(file, sizeof(file), "%s/gmt_typst_%d.tmp", dir, (int)getpid());
	if ((fp = fopen(file, "wb")) == NULL) return false;
	fclose(fp);
	remove(file);
	return true;
}

GMT_LOCAL bool gmttypst_checksum_ok(const char *file, const char *expected) {
	/* Compare the SHA-256 checksum of the file with the expected one */
	unsigned int k;
	size_t n;
	unsigned char digest[SHA256_BLOCK_SIZE], buffer[BUFSIZ];
	char hex[2*SHA256_BLOCK_SIZE+1] = {""};
	SHA256_CTX ctx;
	FILE *fp = NULL;

	if ((fp = fopen(file, "rb")) == NULL) return false;
	sha256_init(&ctx);
	while ((n = fread(buffer, 1U, sizeof(buffer), fp)) > 0) sha256_update(&ctx, buffer, n);
	fclose(fp);
	sha256_final(&ctx, digest);
	for (k = 0; k < SHA256_BLOCK_SIZE; k++) snprintf(&hex[2*k], 3U, "%02x", digest[k]);
	return (!strcmp(hex, expected));
}

GMT_LOCAL int gmttypst_unpack(struct GMTAPI_CTRL *API, const char *folder, const char *archive, const char *dir) {
	/* Extract only the executable from the archive and place it directly in dir, using the tar of the system */
	char cmd[4*PATH_MAX] = {""};
#ifdef WIN32
	/* Use the one that comes with Windows (10 and later), since any other tar in the path may not know about zip files */
	const char *root = getenv("SystemRoot");
	snprintf(cmd, sizeof(cmd), "\"\"%s\\System32\\tar.exe\" -xf \"%s\" -C \"%s\" --strip-components=1 \"%s/%s\"\"",
		root ? root : "C:\\Windows", archive, dir, folder, TYPST_EXE);
#else
	snprintf(cmd, sizeof(cmd), "tar -xf '%s' -C '%s' --strip-components=1 '%s/%s'", archive, dir, folder, TYPST_EXE);
#endif
	GMT_Report(API, GMT_MSG_DEBUG, "Running %s\n", cmd);
	if (gmt_strfull(cmd, sizeof(cmd)) || system(cmd)) {
#ifdef WIN32
		GMT_Report(API, GMT_MSG_ERROR, "Unable to unpack %s. This needs the tar.exe that comes with Windows 10 and later.\n", archive);
#else
		GMT_Report(API, GMT_MSG_ERROR, "Unable to unpack %s. This needs the commands tar and xz.\n", archive);
#endif
		return GMT_RUNTIME_ERROR;
	}
	return GMT_NOERROR;
}

GMT_LOCAL int gmttypst_place(struct GMT_CTRL *GMT, const char *exe, const char *target) {
	/* Copy the executable to its destination.  Use a temporary name until it is complete */
	int major, minor;
	char partial[PATH_MAX+GMT_LEN32] = {""};
	struct GMTAPI_CTRL *API = GMT->parent;

	snprintf(partial, sizeof(partial), "%s.partial", target);
	if (gmt_rename_file(GMT, exe, partial, GMT_COPY_FILE)) {	/* Has already given the reason */
		remove(partial);
		return GMT_RUNTIME_ERROR;
	}
#ifndef WIN32
	if (chmod(partial, S_IRWXU | S_IRGRP | S_IXGRP | S_IROTH | S_IXOTH)) {
		GMT_Report(API, GMT_MSG_ERROR, "Unable to make %s executable [%s]\n", partial, strerror(errno));
		remove(partial);
		return GMT_RUNTIME_ERROR;
	}
#endif
	if (rename(partial, target)) {
		GMT_Report(API, GMT_MSG_ERROR, "Unable to create %s [%s]\n", target, strerror(errno));
		remove(partial);
		return GMT_RUNTIME_ERROR;
	}
	if (!gmttypst_version(target, &major, &minor)) {
		GMT_Report(API, GMT_MSG_ERROR, "The installed %s does not run on this computer, so it was removed\n", target);
		remove(target);
		return GMT_RUNTIME_ERROR;
	}
	return GMT_NOERROR;
}

int gmt_install_typst(struct GMTAPI_CTRL *API, bool agreed) {
	/* Download and install Typst in the GMT bin directory or, if we cannot write there, in ~/.gmt/bin.
	 * Unless agreed is true we ask the user first.  Any existing typst is left alone. */
	int error = GMT_RUNTIME_ERROR, major = 0, minor = 0;
	char path[PATH_MAX] = {""}, dir[PATH_MAX] = {""}, target[PATH_MAX+GMT_LEN16] = {""}, system_name[GMT_LEN256] = {""};
	char tmpdir[PATH_MAX] = {""}, answer[GMT_LEN16] = {""};
	char archive[PATH_MAX+GMT_LEN128] = {""}, exe[PATH_MAX+GMT_LEN16] = {""};
	struct GMT_CTRL *GMT = API->GMT;
	struct GMTTYPST_SYSTEM *A = NULL;
	struct GMTTYPST_RELEASE R = {"", "", "", "", 0.0};

	if (gmt_find_typst(GMT, path)) {
		if (!gmttypst_version(path, &major, &minor))
			GMT_Report(API, GMT_MSG_ERROR, "Found %s but it does not run. Please remove it and try again.\n", path);
		else if (major == 0 && minor < 12)
			GMT_Report(API, GMT_MSG_ERROR, "Found %s but it is version %d.%d and GMT needs 0.12 or later. Please update or remove it.\n", path, major, minor);
		else {
			GMT_Message(API, GMT_TIME_NONE, "Typst %d.%d is already installed: %s\n", major, minor, path);
			return GMT_NOERROR;
		}
		return GMT_RUNTIME_ERROR;
	}
	if ((A = gmttypst_this_system(system_name, sizeof(system_name))) == NULL) {
		GMT_Report(API, GMT_MSG_ERROR, "There is no Typst executable for this system (%s). See https://typst.app/open-source for other ways to install it.\n", system_name);
		return GMT_RUNTIME_ERROR;
	}

	if (gmttypst_latest(API, A->folder, &R)) return GMT_RUNTIME_ERROR;

	/* Determine where to place it */
	if (GMT->init.runtime_bindir && gmttypst_can_write(GMT->init.runtime_bindir))
		gmt_strncpy(dir, GMT->init.runtime_bindir, PATH_MAX);
	else if (GMT->session.USERDIR) {
		snprintf(target, sizeof(target), "%s/bin", GMT->session.USERDIR);	/* Created below if the user agrees */
		gmt_strncpy(dir, target, PATH_MAX);
	}
	else {
		GMT_Report(API, GMT_MSG_ERROR, "Cannot write in the GMT bin directory and there is no GMT user directory\n");
		return GMT_RUNTIME_ERROR;
	}
	snprintf(target, sizeof(target), "%s/%s", dir, TYPST_EXE);

	GMT_Message(API, GMT_TIME_NONE, "GMT uses Typst to typeset equations. It is a separate program with its own license (Apache 2.0).\n");
	GMT_Message(API, GMT_TIME_NONE, "  Version:     %s for %s\n", (R.version[0] == 'v') ? &R.version[1] : R.version, system_name);
	GMT_Message(API, GMT_TIME_NONE, "  Download:    %s (%.0f MB)\n", R.url, R.size * 1.0e-6);
	GMT_Message(API, GMT_TIME_NONE, "  Install as:  %s\n", target);
	if (!agreed) {	/* Without an answer, e.g., no terminal, we do nothing */
		GMT_Message(API, GMT_TIME_NONE, "Download and install? [y/N] ");
		if (fgets(answer, GMT_LEN16, stdin)) {
			gmt_chop(answer);
			gmt_str_tolower(answer);
		}
		if (strcmp(answer, "y") && strcmp(answer, "yes")) {
			GMT_Message(API, GMT_TIME_NONE, "\nTypst was not installed.\n");
			return GMT_RUNTIME_ERROR;
		}
	}

	if (access(dir, F_OK) && gmt_mkdir(dir)) {
		GMT_Report(API, GMT_MSG_ERROR, "Unable to create directory %s\n", dir);
		return GMT_RUNTIME_ERROR;
	}
	if (gmt_create_tempdir(API, "gmt_typst", tmpdir)) return GMT_RUNTIME_ERROR;
	snprintf(archive, sizeof(archive), "%s/%s", tmpdir, R.name);
	snprintf(exe, sizeof(exe), "%s/%s", tmpdir, TYPST_EXE);

	GMT_Message(API, GMT_TIME_NONE, "Downloading ...\n");
	if (gmt_download_file(GMT, R.name, R.url, archive, true))
		GMT_Report(API, GMT_MSG_ERROR, "Unable to download %s\n", R.url);
	else if (!gmttypst_checksum_ok(archive, R.sha256))	/* Never run anything but the exact file that was released */
		GMT_Report(API, GMT_MSG_ERROR, "The checksum of %s is wrong, so it was discarded\n", R.name);
	else if (gmttypst_unpack(API, A->folder, archive, tmpdir) == GMT_NOERROR)
		error = gmttypst_place(GMT, exe, target);

	if (gmt_remove_dir(API, tmpdir, false))
		GMT_Report(API, GMT_MSG_WARNING, "Unable to remove temporary directory %s\n", tmpdir);
	GMT_Message(API, GMT_TIME_NONE, error ? "Typst was not installed.\n" : "Typst is installed and ready to use in GMT.\n");
	return error;
}
