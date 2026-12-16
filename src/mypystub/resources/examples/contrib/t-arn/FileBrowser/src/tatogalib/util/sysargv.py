import sys


class SysArgv:
    """
    Class for parsing commandline arguments.
    All arguments must be an option string with
    or without a value. All arguments after the 
    special marker ``--`` are treated as extra 
    arguments.
    
    myapp --cli --infilename myinfile --outfilename "my out file" -- --extrabool --extra1 firstExtraArg
    
    .. code-block:: python
    
        args = SysArgs()         # creates the object and parses all arguments from sys.argv
        args.get("cli")          # returns True
        args.get("infilename")   # returns "myinfile"
        args.get("outfilename")  # returns "my out file"
        args.get("whatever")     # returns None
        args.get_extras()        # returns {"extrabool":True, "extra1":"firstExtraArg"}

    """
    _args = {}
    _extras = {}
    
    def __init__(self):
        target_dict = self._args
        lastoption = None
        for arg in sys.argv:
            if arg == "--":
                target_dict = self._extras
                continue
            if arg.startswith("--"):
                lastoption = arg[2:]
                target_dict[lastoption] = True
            else:
                if lastoption is not None:
                    target_dict[lastoption] = arg
                    lastoption = None
                else:
                    pass  # ignore this value
    # __init__
    
    def get(self, option_name):
        """
        Get a commandline argument identified by its option name.
        Returns None if the option name does not exist.
        
        :param str option_name: The name of the option string
        :returns: The value of the option string or None
        :rtype: str or None 
        """
        try:
            return self._args[option_name]
        except KeyError:
            return None
    # get
    
    def get_all(self):
        """
        Get all commandline arguments (without extras)
        
        :returns: The dictionary with the option names and their values
        :rtype: dict 
        """
        return self._args
    # get_all

    def get_extras(self):
        """
        Get the extra arguments
        
        :returns: The dictionary with the extra arguments
        :rtype: dict 
        """
        return self._extras
    # get_extras

    def length(self):
        """
        Gets the number of parsed arguments (without extras)
        
        :returns: number of arguments
        :rtype: int 
        """
        return len(self._args)
    # length

# SysArgv
