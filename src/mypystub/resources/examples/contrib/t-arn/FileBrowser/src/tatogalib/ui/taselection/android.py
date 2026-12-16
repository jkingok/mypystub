from toga_android.widgets import selection

from android import R
from android.util import TypedValue
from android.widget import ArrayAdapter, SpinnerAdapter
from java import dynamic_proxy


class TogaArrayAdapter(dynamic_proxy(SpinnerAdapter)):
    def __init__(self, impl):
        super().__init__()
        self.impl = impl
        self.impl._font_impl = None
        self._default_textsize = -1
        self._default_typeface = None
        self.adapter = ArrayAdapter(
            self.impl._native_activity, R.layout.simple_spinner_item
        )

    def apply_font(self, tv):
        if self.impl._font_impl and tv:
            font = self.impl._font_impl
            tv.setTypeface(font.typeface(default=self._default_typeface))
            tv.setTextSize(TypedValue.COMPLEX_UNIT_PX, font.size(default=self._default_textsize))

    def cache_textview_defaults(self, tv):
        self._default_textsize = tv.getTextSize()
        self._default_typeface = tv.getTypeface()

    # from SpinnerAdapter
    def getDropDownView(self, position, convertView, parent):
        tv = self.adapter.getDropDownView(position, convertView, parent)
        self.apply_font(tv)
        return tv

    # from ArrayAdapter
    def getView(self, position, convertView, parent):
        tv = self.adapter.getView(position, convertView, parent)
        if self._default_textsize == -1:
            self.cache_textview_defaults(tv)
        self.apply_font(tv)
        return tv

    # from ArrayAdapter
    def clear(self):
        return self.adapter.clear()

    # from Adapter
    def getAutofillOptions(self):
        return self.adapter.getAutofillOptions()

    # from Adapter
    def getCount(self):
        return self.adapter.getCount()

    # from Adapter
    def getItem(self, position):
        return self.adapter.getItem(position)

    # from Adapter
    def getItemId(self, position):
        return self.adapter.getItemId(position)

    # from Adapter
    def getItemViewType(self, position):
        return self.adapter.getItemViewType(position)

    # from Adapter
    def getViewTypeCount(self):
        return self.adapter.getViewTypeCount()

    # from Adapter
    def hasStableIds(self):
        return self.adapter.hasStableIds()

    # from ArrayAdapter
    def insert(self, object, index):
        return self.adapter.insert(object, index)

    # from Adapter
    def isEmpty(self):
        return self.adapter.isEmpty()

    # from Adapter
    def registerDataSetObserver(self, observer):
        self.adapter.registerDataSetObserver(observer)

    # from ArrayAdapter
    def remove(self, object):
        self.adapter.remove(object)

    # from ArrayAdapter
    def setDropDownViewResource(self, resource):
        self.adapter.setDropDownViewResource(resource)

    # from Adapter
    def unregisterDataSetObserver(self, observer):
        self.adapter.unregisterDataSetObserver(observer)
# TogaArrayAdapter


class TaSelectionImpl(selection.Selection):

    def create(self):
        super().create()
        # replace ArrayAdapter
        old_adapter = self.adapter
        self.adapter = TogaArrayAdapter(impl=self)
        self.adapter.setDropDownViewResource(R.layout.simple_spinner_dropdown_item)
        self.native.setAdapter(self.adapter)
        old_adapter = None  # noqa: F841

    def set_font(self, font):
        self._font_impl = font._impl
        tv = self.native.getSelectedView()
        if tv:
            self.adapter.apply_font(tv)
    # set_font
