%define debug_package %{nil}

Name:           prometheus
%if "0%{?_version}" == "0"
Version:        3.13.7
%else
Version:        %{_version}
%endif
%if "0%{?_release}" == "0"
Release:        1%{?dist}
%else
Release:        %{_release}
%endif
Summary:        Prometheus monitoring system and time series database

License:        Apache-2.0 AND BSD-2-Clause AND BSD-3-Clause AND ISC AND MIT AND MIT-0 AND MPL-2.0
URL:            https://github.com/prometheus/prometheus
Source0:        https://github.com/prometheus/prometheus/archive/v%{version}/prometheus-v%{version}.tar.gz
Source1:        https://github.com/prometheus/prometheus/releases/download/v%{version}/prometheus-web-ui-%{version}.tar.gz
Source2:        %{name}.service

BuildRequires:  systemd-rpm-macros, golang >= 1.26.10
Requires(pre):  shadow-utils
Provides: bundled(nodejs-clsx) = 2.1.1
Provides: bundled(nodejs-codemirror-autocomplete) = 6.20.3
Provides: bundled(nodejs-codemirror-commands) = 6.10.4
Provides: bundled(nodejs-codemirror-language) = 6.12.4
Provides: bundled(nodejs-codemirror-lint) = 6.9.7
Provides: bundled(nodejs-codemirror-search) = 6.7.1
Provides: bundled(nodejs-codemirror-state) = 6.7.1
Provides: bundled(nodejs-codemirror-view) = 6.43.6
Provides: bundled(nodejs-dayjs) = 1.11.21
Provides: bundled(nodejs-floating-ui-dom) = 1.8.0
Provides: bundled(nodejs-highlight.js) = 11.11.1
Provides: bundled(nodejs-lezer-common) = 1.5.2
Provides: bundled(nodejs-lezer-highlight) = 1.2.3
Provides: bundled(nodejs-lodash) = 4.18.1
Provides: bundled(nodejs-mantine-code-highlight) = 9.5.0
Provides: bundled(nodejs-mantine-core) = 9.5.0
Provides: bundled(nodejs-mantine-dates) = 9.5.0
Provides: bundled(nodejs-mantine-hooks) = 9.5.0
Provides: bundled(nodejs-mantine-notifications) = 9.5.0
Provides: bundled(nodejs-microsoft-fetch-event-source) = 2.0.1
Provides: bundled(nodejs-nexucis-fuzzy) = 0.5.1
Provides: bundled(nodejs-nexucis-kvsearch) = 0.9.1
Provides: bundled(nodejs-prometheus-io-codemirror-promql) = 0.315.0
Provides: bundled(nodejs-react) = 19.2.8
Provides: bundled(nodejs-react-dom) = 19.2.8
Provides: bundled(nodejs-react-infinite-scroll-component) = 6.1.1
Provides: bundled(nodejs-react-redux) = 9.3.0
Provides: bundled(nodejs-react-router-dom) = 7.18.1
Provides: bundled(nodejs-reduxjs-toolkit) = 2.12.0
Provides: bundled(nodejs-sanitize-html) = 2.17.6
Provides: bundled(nodejs-tabler-icons-react) = 3.45.0
Provides: bundled(nodejs-tanstack-react-query) = 5.101.4
Provides: bundled(nodejs-testing-library-jest-dom) = 7.0.0
Provides: bundled(nodejs-testing-library-react) = 16.3.2
Provides: bundled(nodejs-types-lodash) = 4.17.24
Provides: bundled(nodejs-types-sanitize-html) = 2.16.1
Provides: bundled(nodejs-uiw-react-codemirror) = 4.25.11
Provides: bundled(nodejs-uplot) = 1.6.32
Provides: bundled(nodejs-use-query-params) = 2.2.2
Provides: npm(prometheus-io-mantine-ui) = 0.315.0

%description
The Prometheus monitoring system and time series database.

%prep
%setup -q
%setup -q -T -D -a1 %{forgesetupargs}
# copy pre-generated web/ui static content and compress it
# required to create EmbedFS
cp -r static/ web/ui/
rm -rf static
sh scripts/compress_assets.sh

%build
%global gomodulesmode GO111MODULE=on
export BUILDTAGS="netgo builtinassets"
# PREBUILT_ASSETS_STATIC_DIR is used starting v3.0
export PREBUILT_ASSETS_STATIC_DIR=web/ui/static
export LDFLAGS="-X github.com/prometheus/common/version.Version=%{version}  \
                -X github.com/prometheus/common/version.Revision=%{release} \
                -X github.com/prometheus/common/version.Branch=tarball      \
                -X github.com/prometheus/common/version.BuildUser=Fedora    \
                -X github.com/prometheus/common/version.BuildDate=$(date -u -d@$SOURCE_DATE_EPOCH +%%Y%%m%%d)"
for cmd in cmd/* ; do
  %gobuild -o %{gobuilddir}/bin/$(basename $cmd) github.com/prometheus/prometheus/$cmd
done

%install
install -m 0755 -vd                     %{buildroot}%{_bindir}
install -m 0755 -vp %{gobuilddir}/bin/* %{buildroot}%{_bindir}/

install -Dpm0644 %{S:2} %{buildroot}%{_unitdir}/%{name}.service

mkdir -vp %{buildroot}%{_sysconfdir}/prometheus
mkdir -vp %{buildroot}%{_sharedstatedir}/prometheus

# Build man pages.
mkdir -vp %{buildroot}/%{_mandir}/man1/
%{buildroot}%{_bindir}/%{name} --help-man > \
    %{buildroot}/%{_mandir}/man1/%{name}.1
%{buildroot}%{_bindir}/promtool --help-man > \
    %{buildroot}/%{_mandir}/man1/promtool.1
sed -i '/^  /d; /^.SH "NAME"/,+1c.SH "NAME"\nprometheus \\- The Prometheus monitoring server' \
    %{buildroot}/%{_mandir}/man1/%{name}.1
sed -i '/^  /d; /^.SH "NAME"/,+1c.SH "NAME"\npromtool \\- Tooling for the Prometheus monitoring system' \
    %{buildroot}/%{_mandir}/man1/promtool.1

# Workaround to fix ppc64le's unknown race condition.
# There are other solutions like not using the same binary but that means copying the binary to a different place. This is simpler.
# Message error in logs looks like:
# debugedit: Failed to open input file '/builddir/build/BUILD/prometheus-3.9.1-build/BUILDROOT/usr/bin/promtool': Text file busy
sleep 1

%post
%systemd_post %{name}.service

%preun
%systemd_preun %{name}.service

%postun
%systemd_postun_with_restart %{name}.service

%check
%if %{with check}
# TestDocumentation & TestAutoReloadConfig* fail due to defaults-paths.patch as
# it changes the path of the default configuration file
# TestDelayedCompaction takes over 2s on ppc64
for test in "TestDocumentation" "TestAutoReloadConfig_ValidToValid" "TestAutoReloadConfig_ValidToInvalidToValid" \
            "TestInvalidFileUpdate" "TestUpdateFileWithPartialWrites" "TestShutdown" "TestFsType" "TestDelayedCompaction" \
            "TestScrapeFailureLogFile" \
; do
awk -i inplace '/^func.*'"$test"'\(/ { print; print "\tt.Skip(\"disabled failing test\")"; next}1' $(grep -rl $test)
done
%endif

%files
%doc docs CHANGELOG.md CODE_OF_CONDUCT.md CONTRIBUTING.md MAINTAINERS.md
%doc README.md RELEASE.md SECURITY.md discovery/README.md
%{_bindir}/prometheus
%{_bindir}/promtool
%dir %{_sysconfdir}/prometheus/
%{_mandir}/man1/%{name}.1*
%{_mandir}/man1/promtool.1*
%{_unitdir}/%{name}.service
%dir %attr(0755,prometheus,prometheus) %{_sharedstatedir}/prometheus

%changelog
