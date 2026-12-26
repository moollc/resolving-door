// Prints the text Vision finds in an image, one string per line. Used by compound_gui.py to read file
// names off the Resolve inspector and the Paste Attributes dialog (no tesseract on this machine).
// Run: osascript -l JavaScript ocr.js /abs/image.png
ObjC.import('Foundation');
ObjC.import('AppKit');
ObjC.import('Vision');
function run(argv) {
  var img = $.NSImage.alloc.initWithContentsOfFile(argv[0]);
  if (!img || img.isNil()) { return 'ERROR cannot read image'; }
  var cg = img.CGImageForProposedRectContextHints($(), $(), $());
  var req = $.VNRecognizeTextRequest.alloc.init;
  req.recognitionLevel = 0;            // accurate
  req.usesLanguageCorrection = false;
  var h = $.VNImageRequestHandler.alloc.initWithCGImageOptions(cg, $.NSDictionary.dictionary);
  var err = Ref();
  h.performRequestsError($([req]), err);
  var out = [];
  var res = req.results;
  for (var i = 0; i < res.count; i++) {
    out.push(ObjC.unwrap(res.objectAtIndex(i).topCandidates(1).objectAtIndex(0).string));
  }
  return out.join('\n');
}
