#!/usr/bin/env bash
# The static data server must look up its own cached remote grid.

(
    set -e
    mkdir remote-paths
    cd remote-paths
    unset GMT_USERDIR GMT_CACHEDIR GMT_DATADIR
    # Both catalogs and grids are local fixtures. Prevent network fallback.
    export http_proxy=http://127.0.0.1:1 https_proxy=http://127.0.0.1:1 no_proxy= NO_PROXY=

    fixture_home=test-home
    grid=earth_relief_01d_g
    grid_dir=server/earth/earth_relief
    for server in oceania static; do
        data_dir="$fixture_home/.gmt"
        value=17
        if [[ "$server" == static ]]; then
            data_dir+=/static
            value=83
        fi
        mkdir -p "$data_dir/$grid_dir"
        printf '1\n# 6.1.0 or later GMT version required\n/%s/ %s.grd 01d g 1 0 1k 0 2024-01-01 - - geo Test grid\n' \
            "$grid_dir" "$grid" > "$data_dir/gmt_data_server.txt"
        printf '0\n' > "$data_dir/gmt_hash_server.txt"
        grid_path="$data_dir/$grid_dir/$grid.grd"
        HOME="$fixture_home" GMT_DATA_SERVER="$server" gmt grdmath -R0/2/0/2 -I1 "$value" = "$grid_path"
        printf '%s\n' "$grid_path" >> answer.txt
    done

    HOME="$fixture_home" GMT_DATA_SERVER=oceania gmt which -Ga "@$grid" > paths.txt
    HOME="$fixture_home" GMT_DATA_SERVER=static gmt which -Ga "@$grid" >> paths.txt
    # Windows can report absolute paths. Compare paths relative to the test directory.
    LC_ALL=C sed "s|^.*/$fixture_home/|$fixture_home/|" paths.txt > result.txt
    diff -u --strip-trailing-cr answer.txt result.txt > ../fail
)
