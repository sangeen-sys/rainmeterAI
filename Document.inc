;========================
; Documents Title
;========================

[DocumentsTitle]

MeterStyle=StyleText

Text=Documents

X=#Padding#
Y=95

FontSize=13
StringStyle=Bold


;========================
; Add PDF Button
;========================

[AddPDFButton]

MeterStyle=StyleButton

X=#Padding#
Y=125

LeftMouseUpAction=[!Log "Add PDF"]


[AddPDFText]

MeterStyle=StyleButtonText

Text=+ PDF

X=(#Padding#+#ButtonWidth#/2)
Y=140

LeftMouseUpAction=[!Log "Add PDF"]


;========================
; Folder Button
;========================

[AddFolderButton]

MeterStyle=StyleButton

X=(#Padding#+#ButtonWidth#+#ButtonSpacing#)
Y=125

LeftMouseUpAction=[!Log "Add Folder"]


[AddFolderText]

MeterStyle=StyleButtonText

Text=+ Folder

X=(#Padding#+#ButtonWidth#+#ButtonSpacing#+#ButtonWidth#/2)
Y=140

LeftMouseUpAction=[!Log "Add Folder"]


;========================
; Document Count
;========================

[IndexedDocs]

MeterStyle=StyleText

Text=Indexed Documents: 0

X=#Padding#
Y=170

FontColor=180,180,180