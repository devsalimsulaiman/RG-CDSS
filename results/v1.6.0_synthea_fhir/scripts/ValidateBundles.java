// ValidateBundles.java -- runs the official HL7 FHIR Validator engine (org.hl7.fhir.validation,
// from validator_cli.jar) on every *.json file in a folder, FHIR R4 (4.0.1), no terminology server.
// Identical engine to `java -jar validator_cli.jar <file> -version 4.0.1 -tx n/a`, except that the
// HL7 Terminology (THO) and Extensions package versions are passed explicitly, because the CLI pins
// versions that are not obtainable when packages.fhir.org is unreachable.
// Usage: java -cp validator_cli.jar ValidateBundles.java <dir> <thoVersion> <extVersion> <out.tsv>
import org.hl7.fhir.validation.ValidationEngine;
import org.hl7.fhir.model.utilities.formats.FhirFormat;
import org.hl7.fhir.utilities.validation.ValidationMessage;
import java.nio.file.*; import java.util.*; import java.io.*;

public class ValidateBundles {
  public static void main(String[] a) throws Exception {
    Path dir = Paths.get(a[0]);
    ValidationEngine ve = new ValidationEngine.ValidationEngineBuilder()
        .withVersion("4.0.1").withNoTerminologyServer().withCanRunWithoutTerminologyServer(true)
        .withThoVersion("none".equals(a[1])?null:a[1]).withExtensionsVersion("none".equals(a[2])?null:a[2]).withUserAgent("rgcdss-validation")
        .fromSource("hl7.fhir.r4.core#4.0.1");
    ve.prepare();
    List<Path> files = new ArrayList<>();
    try (DirectoryStream<Path> ds = Files.newDirectoryStream(dir, "*.json")) { for (Path p : ds) files.add(p); }
    Collections.sort(files);
    int nErr=0, nWarn=0, nInfo=0, filesWithErr=0;
    try (PrintWriter out = new PrintWriter(new FileWriter(a[3]))) {
      out.println("file\tlevel\tlocation\ttype\tmessage");
      for (Path f : files) {
        List<ValidationMessage> msgs = new ArrayList<>();
        ve.validate(Files.readAllBytes(f), FhirFormat.JSON, new ArrayList<>(), msgs);
        boolean err=false;
        for (ValidationMessage m : msgs) {
          String lvl = m.getLevel().toCode();
          if (lvl.equals("error")||lvl.equals("fatal")) { nErr++; err=true; } else if (lvl.equals("warning")) nWarn++; else nInfo++;
          out.println(f.getFileName()+"\t"+lvl+"\t"+m.getLocation()+"\t"+m.getType()+"\t"+m.getMessage().replace('\t',' ').replace('\n',' '));
        }
        if (err) filesWithErr++;
      }
    }
    System.out.println("FILES="+files.size()+" FILES_WITH_ERRORS="+filesWithErr+" ERRORS="+nErr+" WARNINGS="+nWarn+" INFO="+nInfo);
  }
}
