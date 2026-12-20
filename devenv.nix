{ pkgs, lib, config, inputs, ... }:

{
    languages.python = {
        enable = true;
        version = "3.15";
        uv = {
            enable = true;
            sync.enable = true;
        };
    };

    services.postgres = {
        enable = true;
        package = pkgs.postgresql_18;
        initialDatabases = [
            {
                name = "sambo";
            }
        ];
    };

    packages = with pkgs; [
        nil
        nixpkgs-fmt
        python315Packages.django-types
        python315Packages.ty
        python315Packages.types-python-dateutil
        ruff
        shellcheck
        yaml-language-server
    ];

    dotenv.enable = true;

    scripts.deploy.exec = "bin/deploy";

    cachix.pull = [ "nixpkgs-python" ];
}
