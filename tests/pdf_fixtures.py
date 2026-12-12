"""Fixture PDF sintetiche in memoria: non aprire/renderizzare, nessun dato o rete reali."""
import io
from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,DecodedStreamObject,DictionaryObject,NameObject,
    NumberObject,RectangleObject,TextStringObject,
)


def benign_pdf():
    writer=PdfWriter();writer.add_blank_page(width=100,height=100)
    stream=io.BytesIO();writer.write(stream);return stream.getvalue()


def annotation_pdf(kind,*,uri='https://example.invalid/',indirect_action_name=False):
    """kind: uri, launch, gotor, submit, 3d, sound, movie, screen, attachment.

    3D contiene un segnaposto U3D, non un exploit né un modello renderizzabile.
    Sound contiene pochi campioni nulli. I nomi esterni sono sentinelle inesistenti.
    La prova riguarda il riconoscimento del tipo/azione PDF, non il comportamento viewer.
    """
    writer=PdfWriter();page=writer.add_blank_page(width=100,height=100)
    annotation=DictionaryObject({
        NameObject('/Type'):NameObject('/Annot'),
        NameObject('/Rect'):RectangleObject([0,0,10,10]),
    })
    if kind in ('uri','launch','gotor','submit'):
        name={'uri':'/URI','launch':'/Launch','gotor':'/GoToR','submit':'/SubmitForm'}[kind]
        subtype=NameObject(name)
        if indirect_action_name:subtype=writer._add_object(subtype)
        action=DictionaryObject({NameObject('/S'):subtype})
        action[NameObject('/URI' if kind=='uri' else '/F')]=TextStringObject(uri if kind=='uri' else 'qa-sentinel-missing')
        annotation.update({NameObject('/Subtype'):NameObject('/Link'),NameObject('/A'):action})
    elif kind=='3d':
        stream=DecodedStreamObject();stream.set_data(b'U3D\x00qa-fixture-not-a-model')
        stream.update({NameObject('/Type'):NameObject('/3D'),NameObject('/Subtype'):NameObject('/U3D')})
        annotation.update({NameObject('/Subtype'):NameObject('/3D'),NameObject('/3DD'):writer._add_object(stream),
            NameObject('/3DA'):DictionaryObject({NameObject('/A'):NameObject('/PO')})})
    elif kind=='sound':
        stream=DecodedStreamObject();stream.set_data(b'\x00'*16)
        stream.update({NameObject('/Type'):NameObject('/Sound'),NameObject('/R'):NumberObject(44100),
            NameObject('/C'):NumberObject(1),NameObject('/B'):NumberObject(16)})
        annotation.update({NameObject('/Subtype'):NameObject('/Sound'),NameObject('/Sound'):writer._add_object(stream)})
    elif kind=='movie':
        annotation.update({NameObject('/Subtype'):NameObject('/Movie'),NameObject('/Movie'):
            DictionaryObject({NameObject('/F'):TextStringObject('qa-sentinel-missing.mov')})})
    elif kind=='screen':
        annotation[NameObject('/Subtype')]=NameObject('/Screen')
    elif kind=='attachment':
        annotation.update({NameObject('/Subtype'):NameObject('/FileAttachment'),NameObject('/FS'):
            DictionaryObject({NameObject('/Type'):NameObject('/Filespec'),NameObject('/F'):TextStringObject('qa-sentinel-missing.txt')})})
    else:raise ValueError('Unknown fixture kind')
    page[NameObject('/Annots')]=ArrayObject([writer._add_object(annotation)])
    stream=io.BytesIO();writer.write(stream);return stream.getvalue()


ACTIVE_MEDIA_KINDS=('3d','sound','movie','screen','attachment')
UNSAFE_URIS=('javascript:qaSentinel()','JaVaScRiPt:qaSentinel()','file://qa.invalid/sentinel',
             'data:text/plain,qa-sentinel','custom-qa:sentinel')
SAFE_URIS=('http://example.invalid/','https://example.invalid/')
