#!/usr/bin/osascript -l JavaScript
// make-profile.js NEW_NAME OUT.terminal [SOURCE_PROFILE]
// Copies your current Terminal profile and changes one thing: Bangla letters come from "Bangla Terminal". Your own font
// stays for everything else, and your original profile is only read.
ObjC.import('AppKit'); ObjC.import('CoreText');
function run(argv) {
  const [name, out, wanted] = argv, prefs = $.NSUserDefaults.alloc.initWithSuiteName('com.apple.Terminal');
  const app = '/System/Applications/Utilities/Terminal.app/Contents/Resources/';
  const source = wanted || ObjC.unwrap(prefs.stringForKey('Default Window Settings')) || 'Basic';
  const all = prefs.dictionaryForKey('Window Settings');
  let p = all.isNil() ? all : all.objectForKey(source);
  if (p.isNil()) p = $.NSDictionary.dictionaryWithContentsOfFile(app + 'Initial Settings/' + source + '.terminal');   // built-in, never edited
  if (p.isNil()) throw new Error('cannot find your Terminal profile "' + source + '"');
  // Terminal's own SF Mono is private to Terminal.app; make it visible here so the font setting can be read
  const fonts = $.NSFileManager.defaultManager.contentsOfDirectoryAtPathError(app + 'Fonts', null);
  if (!fonts.isNil()) ObjC.deepUnwrap(fonts).forEach(f => $.CTFontManagerRegisterFontsForURL($.NSURL.fileURLWithPath(app + 'Fonts/' + f), 1, null));
  const data = p.objectForKey('Font');
  let font = data.isNil() ? data : $.NSKeyedUnarchiver.unarchivedObjectOfClassFromDataError($.NSFont, data, null);
  if (font.isNil()) font = $.NSFont.userFixedPitchFontOfSize(0);
  const bangla = $.NSFontDescriptor.fontDescriptorWithFontAttributes($({ NSFontNameAttribute: 'BanglaTerminal-Light' }));
  const desc = font.fontDescriptor.fontDescriptorByAddingAttributes($({ NSCTFontCascadeListAttribute: $([bangla]) }));
  const both = $.NSFont.fontWithDescriptorSize(desc, font.pointSize), m = p.mutableCopy;
  m.setObjectForKey($.NSKeyedArchiver.archivedDataWithRootObjectRequiringSecureCodingError(both, true, null), 'Font');
  m.setObjectForKey($(name), 'name');
  if (!m.writeToFileAtomically(out, true)) throw new Error('cannot write ' + out);
  return source + '\t' + ObjC.unwrap(font.fontName) + ' ' + font.pointSize;
}
