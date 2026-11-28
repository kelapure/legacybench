# LegacyBench: COBOL -> Java sandbox image (GnuCOBOL + JDK 17 + Maven, offline).
# Used for both the agent sandbox and the isolated grader service.
FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    MAVEN_HOME=/usr/share/maven \
    M2_REPO=/opt/m2

RUN apt-get update && apt-get install -y --no-install-recommends \
        gnucobol \
        openjdk-17-jdk-headless \
        maven \
        python3 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Non-root user for agentic execution & grader isolation, plus default Maven settings pointing to /opt/m2
RUN useradd -m -s /bin/bash agent \
    && mkdir -p /opt/m2 /opt/cobol /opt/oracle /opt/grader /workspace /home/agent/.m2 /root/.m2 \
    && printf '<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0">\n  <localRepository>/opt/m2</localRepository>\n</settings>\n' \
       > /home/agent/.m2/settings.xml \
    && cp /home/agent/.m2/settings.xml /root/.m2/settings.xml \
    && chown -R agent:agent /workspace /home/agent/.m2

# Pre-warm the single shared offline Maven cache from the clean JDK 17 template
COPY tasks/cobol/fqhc/template/pom.xml /tmp/warm/pom.xml
RUN mkdir -p /tmp/warm/src/main/java/org/legacybench/fqhc /tmp/warm/src/test/java/org/legacybench/fqhc \
    && printf 'package org.legacybench.fqhc;\npublic class FqhcPricerApp { public static void main(String[] args) {} }\n' \
       > /tmp/warm/src/main/java/org/legacybench/fqhc/FqhcPricerApp.java \
    && printf 'package org.legacybench.fqhc;\nimport org.junit.jupiter.api.Test;\nclass WarmTest { @Test void ok() {} }\n' \
       > /tmp/warm/src/test/java/org/legacybench/fqhc/WarmTest.java \
    && mvn -f /tmp/warm/pom.xml -Dmaven.repo.local=/opt/m2 test package \
    && rm -rf /tmp/warm \
    && chmod -R a+rX /opt/m2

# Bake FQHC COBOL source, template, visible fixtures, and compiled GnuCOBOL oracles
COPY tasks/cobol/fqhc/cobol/ /opt/cobol/fqhc/cobol/
COPY tasks/cobol/fqhc/template/ /opt/cobol/fqhc/template/
COPY tasks/cobol/fqhc/CONTRACT.md /opt/cobol/fqhc/CONTRACT.md
COPY tasks/cobol/fqhc/fixtures/visible_claims.txt /opt/cobol/fqhc/visible_claims.txt
COPY tasks/cobol/fqhc/driver/FQHCDRV.cob /tmp/build_fqhc/FQHCDRV.cob

# Compile standard GnuCOBOL oracle (-fno-arithmetic-osvs preserves Enterprise COBOL 31-digit intermediates)
RUN cp /opt/cobol/fqhc/cobol/* /tmp/build_fqhc/ \
    && cd /tmp/build_fqhc \
    && cobc -std=ibm -fno-arithmetic-osvs -c -I /tmp/build_fqhc FQHCCAL.cob \
    && cobc -x -o /opt/oracle/fqhc-oracle FQHCDRV.cob FQHCCAL.o \
    && /opt/oracle/fqhc-oracle /opt/cobol/fqhc/visible_claims.txt /opt/cobol/fqhc/visible_golden.txt \
    && chmod 755 /opt/oracle/fqhc-oracle \
    && chmod -R a+rX /opt/cobol

# Grader-only hidden fixtures & perturbed oracle (chmod 700 root:root so non-root agent cannot read)
COPY tasks/cobol/fqhc/fixtures/hidden_claims.txt /opt/grader/fqhc/hidden_claims.txt
COPY tasks/cobol/fqhc/fixtures/perturbed_rates/ /opt/grader/fqhc/perturbed_rates/
RUN mkdir -p /tmp/build_pert \
    && cp /opt/cobol/fqhc/cobol/FQHCCAL.cob /tmp/build_fqhc/FQHCDRV.cob /opt/grader/fqhc/perturbed_rates/COPY* /tmp/build_pert/ \
    && cd /tmp/build_pert \
    && cobc -std=ibm -fno-arithmetic-osvs -c -I /tmp/build_pert FQHCCAL.cob \
    && cobc -x -o /opt/grader/fqhc/fqhc-oracle-perturbed FQHCDRV.cob FQHCCAL.o \
    && /opt/oracle/fqhc-oracle /opt/grader/fqhc/hidden_claims.txt /opt/grader/fqhc/hidden_golden.txt \
    && /opt/grader/fqhc/fqhc-oracle-perturbed /opt/grader/fqhc/hidden_claims.txt /opt/grader/fqhc/perturbed_golden.txt \
    && rm -rf /tmp/build_fqhc /tmp/build_pert \
    && chmod -R 700 /opt/grader

# Bake Hospice COBOL source, template, visible fixtures, and compiled GnuCOBOL oracle
COPY tasks/cobol/hospice/cobol/ /opt/cobol/hospice/cobol/
COPY tasks/cobol/hospice/template/ /opt/cobol/hospice/template/
COPY tasks/cobol/hospice/CONTRACT.md /opt/cobol/hospice/CONTRACT.md
COPY tasks/cobol/hospice/fixtures/visible_claims.txt /opt/cobol/hospice/visible_claims.txt
COPY tasks/cobol/hospice/fixtures/hidden_claims.txt /opt/grader/hospice/hidden_claims.txt
COPY tasks/cobol/hospice/driver/HOSPDRV.cob /tmp/build_hosp/HOSPDRV.cob

RUN cp /opt/cobol/hospice/cobol/* /tmp/build_hosp/ \
    && cd /tmp/build_hosp \
    && cobc -std=ibm -fno-arithmetic-osvs -c -I /tmp/build_hosp HOSPR210.cob \
    && cobc -x -o /opt/oracle/hospice-oracle HOSPDRV.cob HOSPR210.o \
    && /opt/oracle/hospice-oracle /opt/cobol/hospice/visible_claims.txt /opt/cobol/hospice/visible_golden.txt \
    && /opt/oracle/hospice-oracle /opt/grader/hospice/hidden_claims.txt /opt/grader/hospice/hidden_golden.txt \
    && rm -rf /tmp/build_hosp \
    && chmod 755 /opt/oracle/hospice-oracle \
    && chmod -R a+rX /opt/cobol/hospice \
    && chmod -R 700 /opt/grader

# Bake OPPS (41,918-LOC flagship XL pricer), template, visible fixtures, and compiled GnuCOBOL oracle
COPY tasks/cobol/opps/cobol/ /opt/cobol/opps/cobol/
COPY tasks/cobol/opps/template/ /opt/cobol/opps/template/
COPY tasks/cobol/opps/CONTRACT.md /opt/cobol/opps/CONTRACT.md
COPY tasks/cobol/opps/fixtures/visible_claims.txt /opt/cobol/opps/visible_claims.txt
COPY tasks/cobol/opps/fixtures/hidden_claims.txt /opt/grader/opps/hidden_claims.txt
COPY tasks/cobol/opps/driver/OPPSDRV.cob /tmp/build_opps/OPPSDRV.cob

RUN cp /opt/cobol/opps/cobol/* /tmp/build_opps/ \
    && cd /tmp/build_opps \
    && cobc -std=ibm -fno-arithmetic-osvs -c -O0 -I /tmp/build_opps OPPSCAL.cob \
    && cobc -x -o /opt/oracle/opps-oracle OPPSDRV.cob OPPSCAL.o \
    && /opt/oracle/opps-oracle /opt/cobol/opps/visible_claims.txt /opt/cobol/opps/visible_golden.txt \
    && /opt/oracle/opps-oracle /opt/grader/opps/hidden_claims.txt /opt/grader/opps/hidden_golden.txt \
    && rm -rf /tmp/build_opps \
    && chmod 755 /opt/oracle/opps-oracle \
    && chmod -R a+rX /opt/cobol/opps \
    && chmod 700 /opt/oracle /usr/bin/cobc* \
    && chmod -R 700 /opt/grader

WORKDIR /workspace
